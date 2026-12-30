# Anime Character Modeling · v0.2a

A Blender workflow for agents working from an illustration, a generated mesh or an editable head. Its main test is simple. A character should keep the same expression and geometry when the camera moves, and the same material should respond to a new light.

**[Agent entry point](SKILL.md) · [中文](README.md) · [Getting started](docs/快速开始.md) · [Script guide](docs/脚本使用.md)**

![Two-tone and painterly shading under one light](examples/left.png)

The left sphere uses two-tone shading. The right one uses a painterly palette. [Compare three lighting directions](examples/换光练习.md) with the same camera and materials.

The production guides and templates are in Chinese. Ask your agent to read them and report in your preferred language. Keep the whole folder together. Store personal references and Blender projects in a separate working directory.

## Give this to your agent

> Read SKILL.md first. Check the tools available on this machine and explain which route fits my input. Search public GitHub repositories for any missing retopology, body topology or rigging skills. Recommend compatible tools before installing them. Work on a copy. Deliver an editable head, matched views and a rollback file. Preserve a natural turn when drawings disagree. Get authorization before uploading references or using paid services.

- **[Route A](references/A线_AI生成建模.md)** starts with image-to-3D or an existing generated asset. Inspect it without textures and keep only reliable volumes. Rebuild fragile regions.
- **[Route B](references/B线_可编辑建模.md)** starts with a low-resolution control cage or an existing head. Preserve usable expression keys, vertex order and rig behavior.
- **[Face review](references/脸型保护.md)** separates perspective, expression and occlusion from geometry. Compare a candidate against a known good version, including a view that was held out during editing.
- **[Two-tone](references/二分着色.md)** and **[painterly](references/厚涂着色.md)** shading share the same relighting tests. Image generation is optional. Choose any suitable model if needed.

## Local tools

Use Blender for modeling, clay renders, the camera probe and the EEVEE material study. Use a separate Python 3.10+ environment for optional image measurements. Only that tool requires [NumPy and Pillow](requirements.txt) outside Blender. Project setup and PNG metadata cleanup use Python's standard library. See the [commands and input conventions](docs/脚本使用.md). The measurement demo uses synthetic data. A low error score alone cannot establish likeness.

The package includes 15 task guides, reusable prompts, anonymized examples and project handoff templates. It contains no character meshes, model weights or third-party add-ons. See [sharing checks](docs/分享前检查.md) before distributing any project.

Original text and code are available under the [MIT License](LICENSE). Check separate permissions for any software, artwork, trained models and base meshes you use.
