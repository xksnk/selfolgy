#!/usr/bin/env python3
"""Добавление watermark с email покупателя в PDF

Использование:
    python add_watermark.py input.pdf output.pdf --email "buyer@email.com"
    python add_watermark.py input.pdf --email "buyer@email.com"  # перезаписывает input

Примеры:
    python add_watermark.py selfology-book1.pdf selfology-book1-licensed.pdf --email "ivan@mail.ru"

Watermark добавляется:
    1. На copyright page (строка 2) - заполняет поле "Персональная копия"
    2. В metadata PDF - для скрытой идентификации
"""

import argparse
import io
import sys
from pathlib import Path

try:
    from PyPDF2 import PdfReader, PdfWriter
    from reportlab.pdfgen import canvas
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.colors import Color
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
except ImportError as e:
    print(f"Ошибка: не установлены зависимости")
    print(f"Выполните: pip install PyPDF2 reportlab")
    sys.exit(1)


def create_watermark_overlay(email: str, page_width: float, page_height: float) -> io.BytesIO:
    """Создаёт overlay с email для одной страницы

    Текст размещается в нижнем правом углу, полупрозрачный.
    """
    packet = io.BytesIO()
    c = canvas.Canvas(packet, pagesize=(page_width, page_height))

    # Полупрозрачный серый цвет
    c.setFillColor(Color(0.6, 0.6, 0.6, alpha=0.5))
    c.setFont("Helvetica", 8)

    # Текст в правом нижнем углу
    text = f"Licensed to: {email}"
    text_width = c.stringWidth(text, "Helvetica", 8)

    # Позиция: 20pt от правого края, 15pt от низа
    x = page_width - text_width - 20
    y = 15

    c.drawString(x, y, text)
    c.save()

    packet.seek(0)
    return packet


def create_copyright_fill(email: str, page_width: float, page_height: float) -> io.BytesIO:
    """Создаёт overlay для заполнения поля на copyright page

    Текст размещается по центру страницы, в области "Персональная копия".
    """
    packet = io.BytesIO()
    c = canvas.Canvas(packet, pagesize=(page_width, page_height))

    # Тёмно-серый цвет для email (как основной текст)
    c.setFillColor(Color(0.3, 0.3, 0.3, alpha=1.0))
    c.setFont("Helvetica", 11)

    # Позиция: центр страницы, примерно в нижней трети
    # (там где линия для email на copyright page)
    text_width = c.stringWidth(email, "Helvetica", 11)
    x = (page_width - text_width) / 2
    y = page_height * 0.28  # ~28% от низа страницы

    c.drawString(x, y, email)
    c.save()

    packet.seek(0)
    return packet


def add_watermark(
    input_path: str,
    output_path: str,
    email: str,
    copyright_page: int = 1,  # 0-indexed, страница 2 = index 1
    add_footer: bool = True,
    add_metadata: bool = True
) -> dict:
    """Добавляет watermark в PDF

    Args:
        input_path: Путь к исходному PDF
        output_path: Путь для сохранения
        email: Email покупателя
        copyright_page: Индекс страницы с copyright (0-indexed)
        add_footer: Добавлять ли footer на все страницы
        add_metadata: Добавлять ли email в metadata

    Returns:
        dict со статистикой
    """
    reader = PdfReader(input_path)
    writer = PdfWriter()

    total_pages = len(reader.pages)

    for page_num, page in enumerate(reader.pages):
        page_width = float(page.mediabox.width)
        page_height = float(page.mediabox.height)

        # Copyright page - заполняем поле email
        if page_num == copyright_page:
            overlay_packet = create_copyright_fill(email, page_width, page_height)
            overlay_reader = PdfReader(overlay_packet)
            page.merge_page(overlay_reader.pages[0])

        # Footer на всех страницах (кроме обложки и copyright)
        elif add_footer and page_num > copyright_page:
            overlay_packet = create_watermark_overlay(email, page_width, page_height)
            overlay_reader = PdfReader(overlay_packet)
            page.merge_page(overlay_reader.pages[0])

        writer.add_page(page)

    # Metadata с email (скрытая идентификация)
    if add_metadata:
        writer.add_metadata({
            '/LicensedTo': email,
            '/Producer': 'Selfology.me',
            '/Creator': 'ksnk / Selfology',
        })

    # Сохраняем
    with open(output_path, 'wb') as f:
        writer.write(f)

    return {
        'input': input_path,
        'output': output_path,
        'email': email,
        'pages': total_pages,
        'footer_added': add_footer,
        'metadata_added': add_metadata,
    }


def main():
    parser = argparse.ArgumentParser(
        description='Добавление watermark с email покупателя в PDF',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Примеры:
  %(prog)s book.pdf book-licensed.pdf --email "buyer@mail.ru"
  %(prog)s book.pdf --email "buyer@mail.ru"  # перезаписывает исходный файл
  %(prog)s book.pdf out.pdf --email "test@test.com" --no-footer  # только metadata
        '''
    )

    parser.add_argument('input', help='Исходный PDF файл')
    parser.add_argument('output', nargs='?', help='Выходной PDF файл (по умолчанию = input)')
    parser.add_argument('--email', '-e', required=True, help='Email покупателя')
    parser.add_argument('--copyright-page', '-c', type=int, default=1,
                        help='Номер страницы copyright (0-indexed, по умолчанию 1)')
    parser.add_argument('--no-footer', action='store_true',
                        help='Не добавлять footer на страницы')
    parser.add_argument('--no-metadata', action='store_true',
                        help='Не добавлять email в metadata PDF')

    args = parser.parse_args()

    input_path = Path(args.input)
    output_path = Path(args.output) if args.output else input_path

    if not input_path.exists():
        print(f"Ошибка: файл не найден: {input_path}")
        sys.exit(1)

    if not input_path.suffix.lower() == '.pdf':
        print(f"Ошибка: файл должен быть PDF: {input_path}")
        sys.exit(1)

    print(f"Обработка: {input_path}")
    print(f"Email: {args.email}")

    result = add_watermark(
        input_path=str(input_path),
        output_path=str(output_path),
        email=args.email,
        copyright_page=args.copyright_page,
        add_footer=not args.no_footer,
        add_metadata=not args.no_metadata,
    )

    print(f"\n✅ Готово!")
    print(f"   Страниц: {result['pages']}")
    print(f"   Footer: {'да' if result['footer_added'] else 'нет'}")
    print(f"   Metadata: {'да' if result['metadata_added'] else 'нет'}")
    print(f"   Сохранено: {result['output']}")


if __name__ == '__main__':
    main()
