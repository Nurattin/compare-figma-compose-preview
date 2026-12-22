#!/usr/bin/env python3
"""Build a self-contained reference / pixel diff / Compose report. Requires Pillow."""
import argparse
import base64
import html
import io
import json
import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw


def positive(value):
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError('Expected a finite positive number')
    return number


def png_uri(image):
    data = io.BytesIO()
    image.save(data, format='PNG')
    return 'data:image/png;base64,' + base64.b64encode(data.getvalue()).decode('ascii')


def load_image(path):
    with Image.open(path) as original:
        rgba = original.convert('RGBA')
        return Image.alpha_composite(Image.new('RGBA', rgba.size, 'white'), rgba).convert('RGB')


def normalize(image, logical_width):
    if logical_width is None:
        return image
    factor = logical_width * 2 / image.width
    return image.resize((max(1, round(image.width * factor)),
                         max(1, round(image.height * factor))), Image.Resampling.LANCZOS)


def build(reference_path, actual_path, notes, output, reference_width=None, actual_width=None):
    for key in ('reference_state', 'preview_state'):
        state = notes.get(key)
        if not isinstance(state, dict) or not isinstance(state.get('texts'), list) or not all(
                isinstance(t, str) for t in state['texts']):
            raise ValueError(f'notes.{key}.texts must list the input strings in display order')
        if not isinstance(state.get('variant'), str) or not state['variant'].strip():
            raise ValueError(f'notes.{key}.variant must describe the visual state')
    if notes['reference_state'] != notes['preview_state']:
        raise ValueError('Different input states or texts. Correct the fixture and render again.')
    if reference_width != actual_width:
        raise ValueError('Different viewport widths. Render at the reference width.')
    if reference_width is None and notes.get('same_pixel_scale') is not True:
        raise ValueError('Supply both dp widths or confirm equal pixel density in notes.same_pixel_scale')
    if not isinstance(notes.get('context'), str) or not notes['context'].strip():
        raise ValueError('notes.context must be a nonempty string')
    for key in ('differences', 'limitations'):
        values = notes.get(key, [])
        if not isinstance(values, list) or not all(isinstance(v, str) and v.strip() for v in values):
            raise ValueError(f'notes.{key} must be an array of nonempty strings')
    reference = load_image(reference_path)
    actual = load_image(actual_path)
    source_sizes = f'Исходники: эталон {reference.width}×{reference.height} px; Preview {actual.width}×{actual.height} px.'
    reference = normalize(reference, reference_width)
    actual = normalize(actual, actual_width)
    if reference.size != actual.size:
        reason = notes.get('height_difference_reason')
        if reference.width != actual.width or not isinstance(reason, str) or not reason.strip():
            raise ValueError(f'Normalized sizes differ: {reference.size} vs {actual.size}. '
                             'Check viewport, density and crop. For verified intrinsic height '
                             'differences document height_difference_reason.')
        notes = dict(notes, limitations=[*notes.get('limitations', []), reason])
    size = (max(reference.width, actual.width), max(reference.height, actual.height))
    left = Image.new('RGB', size, 'white')
    right = Image.new('RGB', size, 'white')
    left.paste(reference, (0, 0))
    right.paste(actual, (0, 0))
    difference = ImageChops.difference(left, right).point(lambda channel: min(255, channel * 3))
    masks = []
    for item in (reference, actual):
        mask = Image.new('L', size, 0)
        ImageDraw.Draw(mask).rectangle((0, 0, item.width - 1, item.height - 1), fill=255)
        masks.append(mask)
    difference.paste((255, 0, 255), mask=ImageChops.difference(*masks))
    output.mkdir(parents=True, exist_ok=True)
    for name, image in [('reference-normalized', left), ('actual-normalized', right), ('diff', difference)]:
        image.save(output / f'{name}.png')
    comparison = Image.new('RGB', (size[0] * 3, size[1]), 'white')
    for index, image in enumerate((left, difference, right)):
        comparison.paste(image, (size[0] * index, 0))
    comparison.save(output / 'comparison.png')
    panels = ''.join(f'<section><h2>{label}</h2><img alt="{label}" src="{png_uri(image)}"></section>'
                     for label, image in [('Эталон', left), ('Diff · RGB ×3', difference), ('Наш компонент · Preview', right)])
    geometry = f'После нормализации: эталон {reference.width}×{reference.height} px; Preview {actual.width}×{actual.height} px.'
    scale = (f'Общий масштаб: 2 px/dp. Ширины: эталон {reference_width:g} dp; Preview {actual_width:g} dp.'
             if reference_width is not None else 'Исходные px; логический масштаб не установлен, измерения в dp недоступны.')
    def items(values):
        return '<ul>' + ''.join('<li>' + html.escape(value) + '</li>' for value in values) + '</ul>'
    findings = ('<h2>Что отличается</h2>' + items(notes['differences'])) if notes.get('differences') else ''
    limitations = ('<h2>Ограничения</h2>' + items(notes['limitations'])) if notes.get('limitations') else ''
    state = notes['reference_state']
    inputs = html.escape(json.dumps(state, ensure_ascii=False, indent=2))
    report = f'''<!doctype html>
<html lang="ru"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Эталон ↔ Compose Preview</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;margin:24px;color:#202124}}h1{{font-size:24px}}
.panels{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;align-items:start}}
.panels h2{{font-size:18px}}img{{display:block;width:100%;height:auto;border:1px solid #ddd;box-sizing:border-box}}
li{{margin:8px 0}}.context{{white-space:pre-wrap}}small{{color:#555}}</style>
<h1>Эталон ↔ Compose Preview</h1><p class="context">{html.escape(notes['context'])}</p>
<details><summary>Проверенные входные данные из notes.json</summary><pre style="white-space:pre-wrap">{inputs}</pre></details>
<div class="panels">{panels}</div>{findings}{limitations}
<p><small>{html.escape(source_sizes)} {html.escape(geometry)} {html.escape(scale)}</small></p>
<p><small>Diff: абсолютная разница RGB ×3; чёрный — равенство; пурпурный — непарная область размеров.
Прозрачность сведена на белый фон. Нормализация может создавать шум сглаживания.</small></p></html>'''
    (output / 'report.html').write_text(report, encoding='utf-8')
    return output / 'report.html'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--actual', type=Path, required=True)
    parser.add_argument('--notes', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--reference-width-dp', type=positive)
    parser.add_argument('--actual-width-dp', type=positive)
    args = parser.parse_args()
    notes = json.loads(args.notes.read_text(encoding='utf-8'))
    try:
        print(build(args.reference, args.actual, notes, args.output,
                    args.reference_width_dp, args.actual_width_dp))
    except ValueError as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()
