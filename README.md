# Hello, Mage-OS Developer! 👋

Welcome to the Mage-OS DevDocs repository. If you're here to contribute, or even just to learn, we're thrilled to have
you. Below are some guidelines and notes to make your experience with us smooth and beneficial for everyone.

## 🎉 Every Contribution Counts!

We genuinely mean it when we say every contribution counts. Did you spot a typo? Feel the need to correct a spelling
issue? Even these small gestures go a long way in enhancing the quality of our DevDocs. So, don't hesitate. We
appreciate your keen eyes!

## 📋 Issues & Topics

If there's something you'd like to see documented or feel something's amiss, don't just keep it to yourself. Open up an
issue! We're always on the lookout for topics that can add value to Mage-OS DevDocs.

## 🗺 Navigation & New Pages

Want to add a new page? Great! Make sure you reference it in the documentation.md which serves as our central
navigation. This ensures everyone can find your valuable addition.

## 🔀 Renaming & Removing Pages

The file name of a page is its address on the website, so renaming or removing a page breaks the links and bookmarks
that point to it. When you rename or remove a page, add a line to `redirects.yml` with the old file name and the page
that covers the topic now, both without `.md`:

```yaml
old-page-name: new-page-name
```

The website then sends visitors of the old address to the new page. Leave a removed page out of the file if no other
page covers its topic.

## 📄 Formatting & Structure

Every document you create should start with a `# Headline` and be followed by a `[TOC]`. This helps in generating the
Table of Contents.

XML samples that show a whole file, with an `xsi:noNamespaceSchemaLocation`, are validated in CI against the XSD files
of the current Mage-OS release. Run the same check locally with
`python3 .github/scripts/validate_xml_samples.py --source <mageos-magento2 checkout> <page>.md`. To skip a sample on
purpose, for example one that shows a mistake, open its code fence with ` ```xml no-validate `. We plan to add help in the form of GitHub Actions to point out potential Layout Flaws, misspellings,
toxic language, non-inclusive language, or similar issues.

## 🗣 Tone & Voice

Documentation can often feel like a tedious read, but not here. While we aim to be exact and knowledgeable, we also
strive to be beginner-friendly. Put on your informative cap, but remember, our readers range from beginners to experts.
Aim for clarity and simplicity.

## 🎙 Join Our Discord Community

Got questions? Need clarifications? Or just want to chat? Join us on our Discord Server! Hop into the #documentation
channel for all things related to the DevDocs. We're a friendly bunch, and someone's always around to help or have a
chat. Join the Discord Server

## 🖼 Images

A picture's worth a thousand words! If you'd like to add images to your documentation, please place them in the media
directory. This helps keep things neat and organized.

## 🚀 Keep It Simple

We've designed this repository to be as straightforward as possible. You'll mostly find Markdown files and the media
directory here. No fancy structures. No complicated workflows. We like to keep things light and breezy.

## ⚠️ Disclaimer

A portion of our initial documentation was crafted with the assistance of artificial intelligence. While it has provided
valuable insights, not everything has undergone a human review or validation. We're continuously working on enhancing
and verifying the content, but if you spot any inaccuracies, do bring it to our attention.

# Mage-OS Documentation

## 💅🏻 Markup and Features

We support GitHub Flavored Markdown, including code blocks with triple backticks. You can also add highlight areas
within your documentation.

![Preview of Markdown rendered Info Boxes](media%2Fpreview_of_info_boxes.png)

```markdown
> **Note**  
> Lorem ipsum dolor sit amet, consectetur adipisicing elit. Aut dignissimos dolorum exercitationem fuga maxime
perspiciatis quae sapiente sunt veniam, voluptatum?

> **Warning**  
> Lorem ipsum dolor sit amet, consectetur adipisicing elit. Aut dignissimos dolorum exercitationem fuga maxime
perspiciatis quae sapiente sunt veniam, voluptat?
```

For more details, see
the [GitHub Flavored Markdown documentation](https://help.github.com/articles/github-flavored-markdown/).

## Contribution Guidelines

This repository is part of a two-repository project:
- https://github.com/mage-os/devdocs-website has the software that renders the site
- https://github.com/mage-os/devdocs has the documentation

If you want to build devdocs locally or understand more about the build process, see
https://github.com/mage-os/devdocs-website.

Submit all documentation to the `main` branch. It is published at https://devdocs.mage-os.org and describes the latest
Mage-OS release. The
[contribution guide](https://devdocs.mage-os.org/docs/main/how-to-contribute-to-the-magento-2-community) explains the
page conventions and how a page loses the "pending human review" banner.
