# Data Flows

> Generated: 2026-02-22 | Traced from actual source code, every step verified

---

## Flow 1: Onboarding (/start -> answer -> analysis)

### Step-by-step trace

```
[1] User sends /start to Telegram
    selfology_controller.py:253  -- dp.message.register(self.cmd_start, CommandStart())
    selfology_controller.py:336  -- async def cmd_start(self, message, state)

[2] Check/create user in DB
    selfology_controller.py:351  -- await self.user_dao.get_or_create_user(telegram_data)
    selfology_bot/database/user_dao.py:19  -- UserDAO.get_or_create_user()
    EXTERNAL: PostgreSQL (selfology.users) -- INSERT ON CONFLICT DO UPDATE

[3] Check GDPR consent
    selfology_controller.py:354  -- has_consent = user.get('consent', False)
    If no consent:
      selfology_controller.py:358  -- messages.get_message('welcome', 'ru', 'onboarding')
      selfology_controller.py:362  -- state.set_state(OnboardingStates.gdpr_consent)
      EXTERNAL: Redis DB=1 -- FSM state saved

[4] User clicks "Accept GDPR"
    selfology_controller.py:272  -- dp.callback_query.register(callback_gdpr_accept, F.data=="gdpr_accept")
    selfology_bot/bot/handlers/menu_chat.py:75  -- callback_gdpr_accept()
    selfology_bot/bot/handlers/menu_chat.py:82  -- user_dao.update_gdpr_consent(telegram_id, True)
    EXTERNAL: PostgreSQL (selfology.users SET consent=true)

[5] User clicks "Start assessment" -> shows mode selection
    selfology_bot/bot/handlers/menu_chat.py:111  -- callback_assessment_start()
    selfology_bot/bot/handlers/menu_chat.py:122  -- orchestrator.get_unfinished_clusters(user_id)
    selfology_bot/services/onboarding/orchestrator_v2.py  -- checks _sessions cache + DB
    EXTERNAL: PostgreSQL (selfology.user_cluster_progress)
    selfology_bot/bot/handlers/menu_chat.py:152  -- state.set_state(OnboardingStates.choosing_mode)

[6] User clicks "Auto mode" (mode_auto)
    selfology_controller.py:296  -- dp.callback_query.register(callback_mode_auto, F.data=="mode_auto")
    selfology_bot/bot/handlers/onboarding.py:542  -- callback_mode_auto()
    selfology_bot/bot/handlers/onboarding.py:552  -- orchestrator.start_smart_mode(user_id)
    selfology_bot/services/onboarding/orchestrator_v2.py  -- start_smart_mode()
      -> selfology_bot/services/onboarding/cluster_router.py  -- selects next cluster from JSON
      SOURCE: selfology_unified_v3.json or selfology_programs_v2.json (657 questions)
    selfology_bot/bot/handlers/onboarding.py:565  -- _show_cluster_question()
    selfology_bot/bot/handlers/onboarding.py:573  -- state.set_state(OnboardingStates.waiting_for_answer)
    EXTERNAL: Redis DB=1 -- FSM state updated

[7] User types answer (text message)
    selfology_controller.py:281  -- dp.message.register(handle_onboarding_answer, OnboardingStates.waiting_for_answer)
    selfology_bot/bot/handlers/onboarding.py:241  -- handle_onboarding_answer(message, state)
    selfology_bot/bot/handlers/onboarding.py:252  -- orchestrator.get_current_session(user_id)
    selfology_bot/bot/handlers/onboarding.py:264  -- orchestrator.process_answer(user_id, question_id, answer_text)

[8] Answer processing (orchestrator_v2)
    selfology_bot/services/onboarding/orchestrator_v2.py  -- process_answer()
    -> selfology_bot/services/onboarding/orchestrator_analysis.py  -- OrchestratorAnalysisMixin
      [8a] Save answer to DB
           EXTERNAL: PostgreSQL (selfology.user_answers_v2 INSERT)
      [8b] Launch background AI analysis task
           selfology_bot/services/onboarding/analysis_pipeline.py:58  -- AnalysisPipeline.process_answer()
           RUNS IN: asyncio.create_task() (non-blocking)

[9] Analysis Pipeline (background, ~2-5 seconds)
    selfology_bot/services/onboarding/analysis_pipeline.py  -- process_answer()
    [9a] AI Analysis
         selfology_bot/analysis/answer_analyzer.py  -- AnswerAnalyzer.analyze()
         EXTERNAL: OpenAI API (GPT-4o-mini or GPT-4o) -- Big Five traits, emotions, insights
    [9b] Personality Extraction
         selfology_bot/analysis/personality_extractor.py  -- extract personality data
    [9c] Digital Profile Update
         selfology_bot/database/digital_personality_dao.py  -- update personality in DB
         EXTERNAL: PostgreSQL (selfology.digital_personality_profiles UPSERT)
    [9d] Vector Creation
         selfology_bot/analysis/embedding_creator.py  -- create_embeddings()
         EXTERNAL: OpenAI API (text-embedding-3-small, 1536D)
         EXTERNAL: Qdrant (personality_profiles, quick_match collections) -- upsert vectors

[10] Next question or cluster completion
     selfology_bot/bot/handlers/onboarding.py:272  -- if status == 'next_question': show next
     selfology_bot/bot/handlers/onboarding.py:291  -- if status == 'cluster_completed': show completion
```

### External calls summary

| Step | Service | Operation | Latency |
|------|---------|-----------|---------|
| 2 | PostgreSQL | get_or_create_user | <100ms |
| 3 | Redis | set FSM state | <10ms |
| 4 | PostgreSQL | update consent | <50ms |
| 5 | PostgreSQL | check cluster progress | <100ms |
| 6 | JSON file | load questions | <50ms (cached in memory) |
| 8a | PostgreSQL | save answer | <50ms |
| 9a | OpenAI API | GPT analysis | 2000-5000ms |
| 9d | OpenAI API | embedding | 200-500ms |
| 9d | Qdrant | upsert vectors | <50ms |

### Error handling

| Step | Error Handling |
|------|---------------|
| 2 | try/except in controller, shows "Произошла ошибка. Попробуйте позже" |
| 8 | try/except in handle_onboarding_answer:327, generic error message |
| 9a | AnswerAnalyzer has internal try/except, returns None on failure |
| 9d | Qdrant wrapped in try/except at pipeline:117, vectors disabled on failure |
| 9 (all) | Background task -- failure does not block user flow |

---

## Flow 2: AI Chat (user message -> AI response)

### Step-by-step trace

```
[1] User clicks "Chat with AI coach" button or sends /chat
    selfology_controller.py:324  -- dp.callback_query.register(callback_start_chat, F.data=="start_chat")
    selfology_controller.py:258  -- dp.message.register(self.cmd_chat, Command("chat"))

[2] Start chat session
    selfology_bot/bot/handlers/menu_chat.py:192  -- cmd_chat(message, state) OR
    selfology_bot/bot/handlers/menu_chat.py:224  -- callback_start_chat(callback, state)
    selfology_bot/bot/handlers/menu_chat.py:209  -- self.chat_coach.start_chat_session(telegram_id)

[3] ChatCoachService.start_chat_session()
    services/chat_coach.py:196  -- start_chat_session(user_id)
    [3a] Load user context
         services/chat_coach.py:204  -- _load_user_context(user_id)
         EXTERNAL: PostgreSQL (data_access/user_dao.py) -- user data, onboarding answers
         EXTERNAL: Qdrant (data_access/vector_dao.py) -- personality profile vectors
         (Qdrant failure: graceful degradation, returns empty profile)
    [3b] Generate welcome message
         services/chat_coach.py:216  -- _generate_welcome_message(user_context)
         Uses personality data to personalize greeting
    [3c] Save welcome message
         services/chat_coach.py:222  -- user_dao.save_chat_message(user_id, ..., "assistant")
         EXTERNAL: PostgreSQL (selfology.chat_messages INSERT)
    [3d] Set FSM state
         selfology_bot/bot/handlers/menu_chat.py:213  -- state.set_state(ChatStates.active)
         EXTERNAL: Redis DB=1

[4] User sends message in active chat
    selfology_controller.py:325  -- dp.message.register(handle_chat_message, ChatStates.active)
    selfology_bot/bot/handlers/menu_chat.py:247  -- handle_chat_message(message, state)
    selfology_bot/bot/handlers/menu_chat.py:257  -- self.chat_coach.process_message(telegram_id, user_message)

[5] ChatCoachService.process_message()
    services/chat_coach.py:246  -- process_message(user_id, message)
    [5a] Load user context
         services/chat_coach.py:264  -- _load_user_context(user_id)
         EXTERNAL: PostgreSQL + Qdrant (same as 3a)
    [5b] Save user message
         services/chat_coach.py:267  -- user_dao.save_chat_message(user_id, message, "user")
         EXTERNAL: PostgreSQL
    [5c] Analyze message (stateless)
         services/chat_coach.py:272  -- analyzer.analyze_for_insights(message)
         services/message_analyzer.py:17  -- MessageAnalyzer.analyze_for_insights()
         services/chat_coach.py:275  -- analyzer.analyze_intent(message)
         NO EXTERNAL CALLS -- pure pattern matching

[6] AI Model routing
    services/chat_coach.py:278-286  -- build message_context dict
    services/chat_coach.py:289  -- enhanced_router.route(message_context)
    coach/components/enhanced_ai_router.py  -- EnhancedAIRouter.route()
    Returns: recommended model (GPT-4o-mini ~80%, GPT-4o ~15%, Claude Sonnet ~5%)

[7] Build personalized prompt with 6 AI components
    [7a] Adaptive communication style
         coach/components/adaptive_communication_style.py  -- get_style(personality_profile)
    [7b] Deep question generation
         coach/components/deep_question_generator.py  -- suggest_questions(context)
    [7c] Micro interventions
         coach/components/micro_interventions.py  -- get_intervention(context)
    [7d] Confidence calculation
         coach/components/confidence_calculator.py  -- calculate(profile_data)
    [7e] Vector storytelling
         coach/components/vector_storytelling.py  -- generate_narrative(vectors)
    All 6 components are STATELESS, NO external calls

[8] Call AI API
    services/chat_coach.py  -- ai_client.chat_completion(messages, system_prompt)
    selfology_bot/ai/clients.py:28  -- AnthropicClient or OpenAIClient
    EXTERNAL: OpenAI API or Anthropic API
    Latency: 1000-5000ms depending on model

[9] Post-process response
    services/chat_coach.py  -- _markdown_to_html(response)
    services/chat_coach.py  -- save chat message to DB
    EXTERNAL: PostgreSQL (selfology.chat_messages INSERT)

[10] Embed and store (if embedding service available)
     services/message_embedding_service.py  -- create_embedding(message)
     EXTERNAL: OpenAI API (text-embedding-3-small)
     data_access/coach_vector_dao.py  -- store in Qdrant
     EXTERNAL: Qdrant (coach_messages collection)
     (Failure: graceful degradation, response still sent)

[11] Send response to user
     selfology_bot/bot/handlers/menu_chat.py:273  -- _send_long_message(message, response)
     selfology_controller.py:149  -- splits at 4000 chars if needed
     EXTERNAL: Telegram Bot API
```

### External calls summary

| Step | Service | Operation | Latency |
|------|---------|-----------|---------|
| 3a/5a | PostgreSQL | load user + answers | <100ms |
| 3a/5a | Qdrant | personality vectors | <50ms (or skip) |
| 5b/9 | PostgreSQL | save messages | <50ms |
| 5c | None | stateless analysis | <5ms |
| 7 | None | 6 components, all stateless | <10ms total |
| 8 | OpenAI/Anthropic | AI generation | 1000-5000ms |
| 10 | OpenAI + Qdrant | embedding + store | 200-500ms |

### Error handling

| Step | Error Handling |
|------|---------------|
| 3a (Qdrant) | try/except at chat_coach.py:121, sets vector_dao=None |
| 5 | Top-level try/except at menu_chat.py:280, shows generic error |
| 8 (AI API) | Internal retry in ai_client_manager, returns error ChatResponse |
| 10 (embedding) | Non-blocking, failure logged but response still sent |

---

## Flow 3: Profile (/profile -> display)

### Step-by-step trace

```
[1] User sends /profile or clicks "My Profile" button
    selfology_controller.py:255  -- dp.message.register(self.cmd_profile, Command("profile"))
    selfology_controller.py:329  -- dp.callback_query.register(callback_profile, F.data=="show_profile")

[2a] Command handler (/profile)
     selfology_controller.py:376  -- cmd_profile(message)
     selfology_controller.py:383  -- self.user_dao.get_user_profile_data(telegram_id)

[2b] Callback handler (button click)
     selfology_bot/bot/handlers/menu_chat.py:43  -- callback_profile(callback)
     selfology_bot/bot/handlers/menu_chat.py:50  -- self.user_dao.get_user_profile_data(telegram_id)

[3] UserDAO.get_user_profile_data()
    selfology_bot/database/user_dao.py  -- get_user_profile_data(telegram_id)
    EXTERNAL: PostgreSQL
    Query joins: selfology.users + aggregates from selfology.user_answers_v2
    Returns: dict with name, tier, onboarding stats, answer counts

[4] Render profile
    selfology_controller.py:386  -- messages.get_message('user_profile', 'ru', 'general', **profile_data)
    Template: selfology_bot/messages/templates/ru/general.json -> 'user_profile' key
    selfology_controller.py:387  -- messages.get_keyboard('profile_actions', 'ru')
    Returns: InlineKeyboardMarkup with action buttons

[5] Send to user
    selfology_controller.py:389  -- message.answer(text, reply_markup=keyboard, parse_mode='HTML')
    EXTERNAL: Telegram Bot API

[6] Error case (user not found)
    selfology_controller.py:392  -- messages.get_message('access_denied', 'ru', 'errors', ...)
    Shows: "Профиль не найден. Пройдите регистрацию с помощью /start"
```

### External calls summary

| Step | Service | Operation | Latency |
|------|---------|-----------|---------|
| 3 | PostgreSQL | SELECT user + aggregates | <100ms |
| 5 | Telegram API | send message | <200ms |

### Error handling

| Step | Error Handling |
|------|---------------|
| 3 | Returns None if user not found -> step 6 shows access_denied template |
| 2a/2b | No explicit try/except -- relies on aiogram error handling |

---

## Cross-Flow: FSM State Machine

All three flows use Redis-backed FSM (aiogram RedisStorage):

```
/start          -> OnboardingStates.gdpr_consent
GDPR accept     -> OnboardingStates.assessment_intro
Mode select     -> OnboardingStates.choosing_mode
Auto/Program    -> OnboardingStates.waiting_for_answer / waiting_program_answer
Cluster done    -> OnboardingStates.onboarding_complete
/chat           -> ChatStates.active
Main menu       -> state.clear()
Unknown message -> checks DB fallback if FSM state is empty
```

FSM state is persisted in Redis DB=1 (`selfology_controller.py:113`).
On bot restart, states survive. Fallback DB check at `menu_chat.py:326`.
