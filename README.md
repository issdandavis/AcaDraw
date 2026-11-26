# AcaDraw - AI Science Drawing Tool

> **Create Scientific Illustrations in Seconds**

## Clay vision curriculum builder

This repository now also contains an offline, provenance-gated path for turning reviewed scientific drawings into multimodal training records for Clay. It creates caption, scene-graph, and visual-question examples; keeps concept families in disjoint splits; detects duplicate images; records hashes; and can attach receipts from Clay's executable Six Sacred Tongues gateway.

The seed curriculum intentionally starts with training authorization set to `false`. A prompt is not pixel ground truth, and the current AcaDraw terms do not explicitly grant model-training rights for generated output. Nothing enters a Clay training split until a human approves the actual diagram and the output license is recorded.

```powershell
python -m acadraw_clay_vision.cli check --spec curriculum/science_diagrams_v1.json
python -m acadraw_clay_vision.cli plan --spec curriculum/science_diagrams_v1.json --out build/generation_queue.jsonl
```

See [the Clay vision curriculum contract](docs/CLAY_VISION_CURRICULUM.md) for the build command, review schema, Tongues bridge, and controlled training protocol.

This is the official issue repository for AcaDraw. Use this repository to report bugs, request features, ask questions, and provide feedback about [AcaDraw](https://www.acadraw.com).

## 🌐 Official Website

**https://www.acadraw.com**

## 📝 About AcaDraw

AcaDraw is an AI-powered tool that helps researchers, educators, and scientists create professional-grade scientific and nature illustrations in seconds. Simply describe what you want in plain English or Chinese, and AcaDraw generates publication-ready scientific drawings.

### Key Features

- 🎨 **AI-Powered Generation**: Create scientific illustrations using natural language prompts
- 🔬 **Scientific Accuracy**: Generate precise anatomical and technical details for research
- 💬 **Interactive Chat**: Refine and iterate through conversational interface
- 🎯 **Multiple Styles**: Support for vector art, technical drawings, and scientific diagrams
- 🌍 **Bilingual Support**: Works in both English and Chinese
- ⚡ **Instant Preview**: Real-time preview and one-click adjustments

## 🐛 Reporting Issues

Before creating an issue, please:

1. **Search existing issues** to see if your problem has already been reported
2. **Check the website** at https://www.acadraw.com to ensure the issue still exists
3. **Use clear, descriptive titles** that summarize the problem
4. **Provide detailed information** including:
   - Steps to reproduce the issue
   - Expected behavior
   - Actual behavior
   - Browser and device information
   - Screenshots (if applicable)

### Issue Types

- 🐛 **Bug Report**: Something isn't working as expected
- ✨ **Feature Request**: Suggest a new feature or enhancement
- 💡 **Question**: Ask for help or clarification
- 📚 **Documentation**: Report issues with documentation or suggest improvements

## 📋 Issue Template

When creating a new issue, please use the following format:

```markdown
## Issue Type
[ ] Bug Report
[ ] Feature Request
[ ] Question
[ ] Documentation

## Description
<!-- Clear and concise description of the issue -->

## Steps to Reproduce (for bugs)
1. 
2. 
3. 

## Expected Behavior
<!-- What you expected to happen -->

## Actual Behavior
<!-- What actually happened -->

## Environment
- Browser: [e.g., Chrome, Firefox, Safari]
- Device: [e.g., Desktop, Mobile]
- OS: [e.g., Windows, macOS, iOS, Android]
- Language: [English / 中文]

## Screenshots
<!-- If applicable, add screenshots to help explain your problem -->

## Additional Context
<!-- Any other context, logs, or information about the problem -->
```

## 💬 Communication

- **Language**: Please use **English** as the primary language for issues and discussions, so that everyone can read and help. Chinese is also welcome for Chinese users.
- **Be respectful**: We maintain a respectful and inclusive community. Please be kind and constructive in all communications.

## 🔍 Finding Information

- **Website**: https://www.acadraw.com
- **Documentation**: Check the website for guides and tutorials
- **Changelog**: View updates and new features on the website

## ⚠️ Security Issues

**Please do not report security vulnerabilities publicly.** If you discover a security issue, please email us directly at **support@acadraw.com** with the subject line "Security Issue".

## 🤝 Contributing

We appreciate your feedback and contributions! Your issues and suggestions help us improve AcaDraw for everyone.

## 📞 Support

- 📧 **Email**: support@acadraw.com
- 🌐 **Website**: https://www.acadraw.com

## 📜 License

For license information, please refer to the main repository.

---

**Thank you for using AcaDraw and helping us improve!** 🎨✨

