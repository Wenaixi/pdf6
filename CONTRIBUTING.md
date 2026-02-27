# Contributing to PDF6 Pro

Thank you for your interest in contributing to PDF6 Pro! This document provides guidelines for contributing to the project.

## 🚀 Getting Started

### Prerequisites
- Python 3.10+
- pip

### Setting Up Development Environment

1. Fork the repository
2. Clone your fork:
```bash
git clone https://github.com/YOUR_USERNAME/pdf6.git
cd pdf6
```

3. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

4. Install dependencies:
```bash
pip install -r requirements.txt
```

5. Run tests:
```bash
pytest test_core.py -v
```

## 📋 Development Workflow

1. Create a new branch for your feature:
```bash
git checkout -b feature/your-feature-name
```

2. Make your changes
3. Run tests and ensure they pass
4. Commit your changes:
```bash
git commit -m "feat: add your feature description"
```

5. Push to your fork:
```bash
git push origin feature/your-feature-name
```

6. Open a Pull Request

## 📝 Commit Message Guidelines

We follow conventional commits:

- `feat:` - New feature
- `fix:` - Bug fix
- `docs:` - Documentation changes
- `style:` - Code style changes (formatting, etc.)
- `refactor:` - Code refactoring
- `test:` - Test changes
- `chore:` - Build process or auxiliary tool changes

## 🧪 Testing

- Write tests for new features
- Ensure all tests pass before submitting PR
- Maintain code coverage above 80%

## 🎨 Code Style

- Follow PEP 8
- Use type hints where appropriate
- Add docstrings to functions and classes
- Maximum line length: 127 characters

## 🐛 Reporting Bugs

When reporting bugs, please include:
- Python version
- Operating system
- Steps to reproduce
- Expected vs actual behavior
- Error messages

## 💡 Feature Requests

We welcome feature requests! Please:
- Describe the feature clearly
- Explain the use case
- Consider implementation approach

## 📄 License

By contributing, you agree that your contributions will be licensed under the MIT License.

Thank you for contributing! 🖤
