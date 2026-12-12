# GPTBookmark

GPTBookmark is a Chrome extension for bookmarking ChatGPT conversations; it needs no backend or separate information storage because bookmarks stay in the local Chrome profile, and a macOS bundle is included.

> GPTBookmark runs in desktop Chrome on chatgpt.com. The macOS package is a Chrome extension bundle, not a standalone native macOS app.

## Features

- Save a selected passage from a user or assistant message and jump back to it later.
- Keep multiple bookmarks from the same conversation, with editable titles, labels, and notes.
- Browse bookmarks from the current conversation or across conversations; search messages loaded in the current conversation.
- Use the conversation outline to jump between questions and messages, adjust the sidebar and reading layout, and collapse or expand long replies.
- Export and restore bookmarks as JSON, or export the current view as Markdown.

## Screenshots

The example conversation text in these screenshots uses Lorem Ipsum placeholders.

<p><img src="./docs/images/gptbookmark-sidebar-lorem.png" alt="GPTBookmark sidebar open over a ChatGPT conversation with Lorem Ipsum sample text" width="720"></p>

<p><img src="./docs/images/gptbookmark-compact-lorem.png" alt="Compact GPTBookmark bookmark control with a Lorem Ipsum conversation title" width="360"></p>

## Packages

| Package | Details |
| --- | --- |
| Current source | Version 1.1.1 in manifest.json. Load the gptbookmark folder as an unpacked extension on Windows or macOS. |
| macOS bundle | [gptbookmark-mac-1.1.1.zip](./gptbookmark-mac-1.1.1.zip), with the extension files, fonts, and macOS instructions. |
| Older Windows bundle | gptbookmark-1.0.3.zip is an earlier package. Use the current source folder for the latest version. |

## Install in Chrome

### Windows or macOS using the current source

1. Download or clone this repository and locate the gptbookmark folder containing manifest.json.
2. Open chrome://extensions in Chrome and turn on Developer mode.
3. Select Load unpacked and choose the gptbookmark folder.
4. Open or refresh a ChatGPT conversation at https://chatgpt.com.

### macOS using the supplied bundle

1. Download and unzip [gptbookmark-mac-1.1.1.zip](./gptbookmark-mac-1.1.1.zip).
2. In Chrome, open chrome://extensions and turn on Developer mode.
3. Select Load unpacked and choose the extracted folder containing manifest.json.
4. Open or refresh a ChatGPT conversation.

After editing the extension files, reload GPTBookmark in chrome://extensions and refresh the ChatGPT tab.

## Use

1. Select text inside a ChatGPT message. The floating plus button appears beside the selection.
2. Choose the button to save the passage. Open the GPTBookmark sidebar to view, edit, label, annotate, or revisit saved items.
3. Switch between the current conversation and all saved conversations, or search messages currently loaded in the conversation.
4. Use the sidebar controls to navigate the conversation outline and adjust the reading layout.
5. Export a JSON backup regularly. Restore it from the sidebar when needed; Markdown export creates a shareable list of the selected bookmarks.

## Storage and privacy

Bookmarks, highlights, and preferences are stored locally in the Chrome profile using the extension storage permission. The extension has no server component; its content script is restricted to chatgpt.com. Removing the extension or Chrome profile can remove local data, so export a JSON backup first.

## Limitations

GPTBookmark only runs on chatgpt.com. It locates saved passages using message identifiers, selected text, and surrounding text. If a message is edited, deleted, or not loaded, the original passage may not be found.

## Files

- manifest.json and content.js: current extension source.
- fonts/: bundled Open Sans fonts used by the sidebar.
- gptbookmark-mac-1.1.1.zip and README-MAC.md: macOS package and installation guide.
- gptbookmark-1.0.3.zip: older Windows package.

