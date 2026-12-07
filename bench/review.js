// Submit an article to a chat platform and capture the review.
//
// Usage: ego-browser nodejs < review.js
// Config: bench/review_config.json
//   { "platform": "chatgpt", "promptFile": "...", "outFile": "...",
//     "waitMs": 600000 }
const fs = await import("node:fs/promises");

const CONFIG = JSON.parse(
  await fs.readFile(
    "/Users/apple/ai-plans-rnd/bench/review_config.json",
    "utf8",
  ),
);
const PROMPT = await fs.readFile(CONFIG.promptFile, "utf8");

const PLATFORMS = {
  chatgpt: {
    url: "https://chatgpt.com/",
    composer: "loc=role:textbox[name='Ask ChatGPT']",
    answerSel: "h4.sr-only",
    afterLabel: /ChatGPT said/i,
    newChat: "loc=role:button[name='New chat']",
  },
  claude: {
    url: "https://claude.ai/new",
    composer: "loc=role:textbox[name='Write your prompt to Claude']",
    answerSel: "div.prose",
    afterLabel: null,
    newChat: null,
  },
};

const a = PLATFORMS[CONFIG.platform];
if (!a) {
  console.log("unknown platform: " + CONFIG.platform);
  process.exit(1);
}

function stripChrome(text) {
  let out = text;
  for (const m of [
    "Do you like this personality?",
    "ChatGPT can make mistakes",
    "You're using the free version",
    "Latest response",
    "Claim offer",
    "Claude is AI and can make mistakes",
    "Create a doc",
  ]) {
    const i = out.indexOf(m);
    if (i >= 0) out = out.slice(0, i);
  }
  let changed = true;
  while (changed) {
    changed = false;
    const trimmed = out.trimStart();
    for (const d of ["Writing", "Python", "Run", "Thinking", "Searching"]) {
      if (trimmed.startsWith(d + "\n") || trimmed === d) {
        out = trimmed.slice(d.length);
        changed = true;
        break;
      }
    }
  }
  return out.trim();
}

async function readDom(page) {
  return await page.evaluate(
    (cfg) => {
      const vis = (el) => el.offsetWidth > 0 && el.offsetHeight > 0;
      const build = (node) => {
        let out = "";
        for (const child of node.childNodes) {
          if (child.nodeType === 3) {
            out += child.nodeValue;
          } else if (child.nodeType === 1) {
            const tag = child.tagName;
            if (tag === "BR") out += "\n";
            else if (tag === "LI")
              out += "\n- " + build(child).replace(/\s+/g, " ").trim() + "\n";
            else if (tag === "PRE")
              out +=
                "\n" +
                (child.innerText || child.textContent || "").trim() +
                "\n";
            else if (
              [
                "P",
                "DIV",
                "H1",
                "H2",
                "H3",
                "H4",
                "UL",
                "OL",
                "BLOCKQUOTE",
              ].includes(tag)
            )
              out += build(child) + "\n";
            else out += build(child);
          }
        }
        return out;
      };
      let container = null;
      if (cfg.afterLabel) {
        const labels = [...document.querySelectorAll("h4.sr-only")].filter(
          (h) => /ChatGPT said/i.test(h.innerText || ""),
        );
        const last = labels[labels.length - 1];
        if (last && last.nextElementSibling)
          container = last.nextElementSibling;
      }
      if (!container) {
        for (const sel of cfg.answerSel.split(", ")) {
          const els = [...document.querySelectorAll(sel)].filter(vis);
          if (els.length) {
            container = els[els.length - 1];
            break;
          }
        }
      }
      if (!container) return { text: "", links: [] };
      const links = [...container.querySelectorAll("a[href]")]
        .map((x) => x.href)
        .filter((h) => /^https?:/i.test(h));
      return { text: build(container), links: [...new Set(links)] };
    },
    { answerSel: a.answerSel, afterLabel: !!a.afterLabel },
  );
}

async function streaming(page) {
  return await page.evaluate(() => {
    const vis = (el) => el.offsetWidth > 0 && el.offsetHeight > 0;
    return [...document.querySelectorAll("button, [role='button']")]
      .filter(vis)
      .filter((b) => {
        const label = (b.getAttribute("aria-label") || "").trim();
        const text = (b.innerText || "").trim();
        return (
          /^stop\b/i.test(label) ||
          /^stop$/i.test(text) ||
          /stop (generating|response|streaming)/i.test(label + " " + text)
        );
      }).length;
  });
}

let task;
try {
  task = await takeOverTaskSpace("chatgpt depth check");
} catch (e) {
  task = await taskSpace("chatgpt depth check");
}
for (const p of await task.pages()) {
  try {
    await p.close();
  } catch (e) {}
}
const page = await task.newPage();
await page.cdp("Network.enable");
await page.goto(a.url, { timeout: 60000 });
await page.waitForTimeout(7000);
if (a.newChat) {
  try {
    await page.click(a.newChat);
    await page.waitForTimeout(1500);
  } catch (e) {}
}

console.log("prompt chars:", PROMPT.length);
await page.click(a.composer);
await page.keyboard.insertText(PROMPT);
await page.waitForTimeout(600);
await page.keyboard.press("Enter");

const waitMs = CONFIG.waitMs || 600000;
const start = Date.now();
let last = "";
let stable = 0;
while (Date.now() - start < waitMs) {
  await page.waitForTimeout(2500);
  const dom = await readDom(page);
  const text = stripChrome(dom.text || "");
  const busy = await streaming(page);
  if (!text) {
    stable = 0;
    continue;
  }
  if (busy) {
    stable = 0;
    last = text;
    continue;
  }
  if (text === last) {
    stable += 1;
    if (stable >= 1) {
      await fs.writeFile(CONFIG.outFile, text);
      console.log("wrote " + CONFIG.outFile + " (" + text.length + " chars)");
      process.exit(0);
    }
  } else {
    stable = 0;
    last = text;
  }
}
await fs.writeFile(CONFIG.outFile, last);
console.log("TIMEOUT, wrote partial (" + last.length + " chars)");
