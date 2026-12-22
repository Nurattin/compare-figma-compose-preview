# Figma ↔ Compose Preview

A Codex skill that compares a Figma PNG export with a Jetpack Compose component. Codex matches the text, component state, and viewport width, then renders the selected preview and generates a visual report. By default, it leaves your component code unchanged.

## Example comparison

| Figma | Diff ×3 | Compose Preview |
| :---: | :---: | :---: |
| ![Reference card with a purple button](docs/reference-normalized.png) | ![Pixel diff highlighting the text outlines and button background](docs/diff.png) | ![Preview with text shifted right and a teal button](docs/actual-normalized.png) |

In the preview, the product name and category sit **8 dp farther to the right**, and the button changes **from purple to teal**. The diff highlights both changes. The headphones, price, and plus sign appear black because their pixels match.

Both cards are mockups created for this example. [build_report.py](scripts/build_report.py) generated the diff from two 360 dp wide images at 2× scale.

## Installation

Run these commands in the environment where Codex runs Python.

```sh
git clone https://github.com/Nurattin/compare-figma-compose-preview.git ~/.agents/skills/compare-figma-compose-preview
python3 -m pip install 'Pillow>=9.1'
android preview render --help
```

Rendering requires an Android project with Jetpack Compose and an Android CLI that supports `preview render`. If the command is unavailable, Codex can use a screenshot renderer already configured in your project.

## Example prompt

Attach a PNG and specify the component name, frame width, and export scale.

> $compare-figma-compose-preview Compare ProductCard with the attached PNG. The frame is 360 dp wide, exported at 2× in light mode. Highlight differences in spacing and colors.

## Reading the report

`comparison.png` shows the reference on the left, the pixel diff in the middle, and the preview on the right. The diff amplifies absolute RGB differences by a factor of three. Black pixels match. Magenta marks areas present in only one image. Anti-aliasing can produce faint outlines around text.

The standalone `report.html` includes the images, dimensions, and comparison settings. If Codex cannot determine the scale, it may provide a visual assessment without a pixel diff.

[Agent instructions and manual script usage (in Russian)](SKILL.md)
