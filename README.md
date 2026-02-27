# pdf6pro

> **Industrial-grade PDF Image Extraction & Replacement System.**
> *Embracing Bauhaus Minimalism: Pure Black, Sharp Corners, Professional Performance.*

**English** | [中文说明](./README_zh.md)

---

## 📸 Overview

**pdf6pro** is a high-precision utility designed for professional workflows. It solves the critical pain points of PDF image manipulation: rotation misalignment, quality loss, and complex replacement processes. Built with a "Darkroom" philosophy, it provides a distraction-free environment for pixel-perfect results.

### 💡 The Story: Finding the "Missing Piece" of the Puzzle

Picture this: you've just generated an outstanding PDF with **NotebookLM**. As a cutting-edge AI tool, it delivers documents with near-flawless text and structure. But as a perfectionist, you notice those tiny, nagging details—a slightly low-res image or a minor rotation misalignment. They don't break the document, but they stand in the way of true professional excellence.

You try to fix it, only to realize that PDFs are like "black boxes." Extracting the image loses its rotation data. Replacing it? You end up with misaligned visuals or a corrupted file. Most people would just give up. But for those of us who live for the details, "good enough" is never enough.

That’s why we built **pdf6pro**.

Think of it as a "surgical strike" for your documents. It identifies that one problematic image without disturbing the rest of the PDF’s anatomy. You extract it with surgical precision (preserving every bit of rotation data), send it off to a heavyweight like **Bananapro** for an AI-powered glow-up, and then bring it back home.

With our "Atomic Replacement" tech, the new image snaps perfectly into place. No misalignment. No structure loss. Just pure, unadulterated perfection.

This isn't just a utility; it's a "Pixel-Level Redemption." From the first draft in NotebookLM to the final AI-enhanced masterpiece, **pdf6pro** is the final, glorious step in the AIGC workflow. It’s how you get from 99% to 100%.

## ✨ Core Features

- **Industrial Extraction**: Extract images with deep matrix analysis to preserve original physical rotation.
- **Darkroom Station**: A high-contrast preview environment with dynamic checkerboard backgrounds for transparency clarity.
- **Atomic Replacement**: 1:1 pixel-perfect replacement while maintaining PDF structural integrity.
- **⚡ Batch Processing**: Multi-threaded batch extraction and conversion for efficient workflow.
- **Bauhaus Aesthetic**: Zero-radius UI design, pure black theme, and high-precision typography.
- **i18n Professional**: Seamless English/Chinese switching with a focus on technical clarity.

## 🛠 Tech Stack

- **Engine**: [PyMuPDF (fitz)](https://github.com/pymupdf/PyMuPDF) - The industry standard for PDF parsing.
- **GUI**: [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) - Modern, hardware-accelerated interface.
- **Processing**: [Pillow (PIL)](https://python-pillow.org/) - Lossless image transformation.
- **Batch**: Multi-threaded processing with progress tracking and report generation.
- **Design**: Bauhaus-inspired minimalist layout.

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- Dependencies: `pip install pymupdf customtkinter pillow`

### GUI Mode
```bash
python main_gui.py
```

### Batch Processing Mode
```bash
# Batch extract all images from directory
python -c "from batch_processor import batch_extract; batch_extract('./pdfs', './output')"

# Batch convert to PNG
python -c "from batch_processor import batch_convert; batch_convert('./pdfs', 'png', './converted')"
```

## 📐 Design Philosophy

1. **Zero Radius**: All UI elements use `corner_radius=0` to convey industrial precision.
2. **High Contrast**: `#000000` background with `#FFFFFF` text for maximum legibility.
3. **English First**: Technical interfaces maintain English labels to ensure professional consistency.

## 📜 License

This project is licensed under the [MIT License](LICENSE).

---

Developed with 🖤 for the PDF Professionals.
Designed by **Industrial Minimalist**.
