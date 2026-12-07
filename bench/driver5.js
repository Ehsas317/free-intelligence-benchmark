// Free Intelligence Benchmark driver v5 - final.
//
// Answers are captured as RAW MODEL TEXT, not as rendered page text:
//   claude     : SSE content_block_delta text straight from the completion
//                endpoint (the DOM renderer applies smart quotes that the
//                model never emitted).
//   chatgpt    : the assistant turn's own container, with <li> rebuilt as
//                "- " lines and UI chrome stripped.
//   gemini     : model-response markdown container, same normalisation.
//   perplexity : answer prose container, same normalisation, plus the
//                citation hrefs (Perplexity renders sources as links, not
//                inline URLs).
//
// Every turn also harvests the platform's own entitlement telemetry
// (rate-limit windows, blocked features, quotas) for the Access Friction
// Ledger.
//
// Input:  bench/run_config.json
// Output: bench/raw/<platform>.jsonl  (one JSON record per attempt)

const fs = await import("node:fs/promises");

const CONFIG = JSON.parse(
  await fs.readFile("/Users/apple/ai-plans-rnd/bench/run_config.json", "utf8"),
);
const PROMPTS = JSON.parse(
  await fs.readFile("/Users/apple/ai-plans-rnd/bench/prompts.json", "utf8"),
);
const OUT = CONFIG.out;

const PLATFORMS = {
  chatgpt: {
    url: "https://chatgpt.com/",
    composer: "loc=role:textbox[name='Ask ChatGPT']",
    answerSel: "h4.sr-only",
    afterLabel: /ChatGPT said/i,
    newChat: "loc=role:button[name='New chat']",
    dropFirst: ["Writing", "Python", "Run", "Thinking", "Searching"],
    cut: [
      "Do you like this personality?",
      "ChatGPT can make mistakes",
      "You're using the free version",
      "Latest response",
      "Claim offer",
    ],
  },
  claude: {
    url: "https://claude.ai/new",
    composer: "loc=role:textbox[name='Write your prompt to Claude']",
    answerSel: "div.prose",
    dropFirst: [],
    cut: ["Claude is AI and can make mistakes", "Create a doc"],
  },
  gemini: {
    url: "https://gemini.google.com/app",
    composer: "loc=role:textbox[name='Enter a prompt for Gemini']",
    answerSel: "div[id^='model-response']",
    dropFirst: [],
    cut: ["Gemini is AI and can make mistakes", "Conversation with Gemini"],
  },
  perplexity: {
    url: "https://www.perplexity.ai/",
    composer: "loc=role:textbox[name='Type @ for connectors']",
    // Perplexity relabels the composer once a conversation has content.
    composerFallbacks: [
      "loc=role:textbox[name='Type / for search modes']",
      "loc=role:textbox",
    ],
    answerSel: "div.prose",
    dropFirst: [],
    cut: ["Check system status", "Run another probe", "Ask a follow-up"],
  },
};

const LIMIT_MARKERS = [
  "you've hit a limit",
  "you have hit a limit",
  "limit reached",
  "too many requests",
  "rate limit",
  "usage limit",
  "message limit",
  "temporarily unavailable",
  "try again later",
  "upgrade to continue",
  "weighted tokens left",
  "all of your requests",
  "quota will reset",
];

const a = PLATFORMS[CONFIG.platform];
if (!a) {
  console.log("unknown platform: " + CONFIG.platform);
  process.exit(1);
}

function now() {
  return new Date().toISOString();
}

// --------------------------------------------------------------- helpers

function stripChrome(text, cutList, dropFirst) {
  let out = text;
  let cut = out.length;
  for (const m of cutList) {
    const i = out.indexOf(m);
    if (i >= 0 && i < cut) cut = i;
  }
  out = out.slice(0, cut);
  let changed = true;
  while (changed) {
    changed = false;
    const trimmed = out.trimStart();
    for (const d of dropFirst) {
      if (trimmed.startsWith(d + "\n") || trimmed === d) {
        out = trimmed.slice(d.length);
        changed = true;
        break;
      }
    }
  }
  return out.trim();
}

// Raw assistant text from the DOM, rebuilt so markdown lists keep their
// "- " marker (the DOM renders <li> without one, which would otherwise look
// like the model never wrote a list).
function domTextScript() {
  const vis = (el) => el.offsetWidth > 0 && el.offsetHeight > 0;
  const build = (node) => {
    let out = "";
    for (const child of node.childNodes) {
      if (child.nodeType === 3) {
        out += child.nodeValue;
      } else if (child.nodeType === 1) {
        const tag = child.tagName;
        if (tag === "BR") {
          out += "\n";
        } else if (tag === "LI") {
          out += "\n- " + build(child).replace(/\s+/g, " ").trim() + "\n";
        } else if (tag === "PRE") {
          out +=
            "\n" + (child.innerText || child.textContent || "").trim() + "\n";
        } else if (
          tag === "P" ||
          tag === "DIV" ||
          tag === "H1" ||
          tag === "H2" ||
          tag === "H3" ||
          tag === "H4" ||
          tag === "UL" ||
          tag === "OL" ||
          tag === "BLOCKQUOTE"
        ) {
          const inner = build(child);
          out += inner + "\n";
        } else {
          out += build(child);
        }
      }
    }
    return out;
  };

  let container = null;
  if (window.__AFTER_LABEL) {
    const labels = [...document.querySelectorAll("h4.sr-only")].filter((h) =>
      /ChatGPT said/i.test(h.innerText || ""),
    );
    const last = labels[labels.length - 1];
    if (last && last.nextElementSibling) container = last.nextElementSibling;
  }
  if (!container) {
    const sels = (window.__ANSWER_SEL || "").split(", ");
    for (const sel of sels) {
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
}

async function readDom(page) {
  // page.evaluate takes one argument, so the config travels as one object.
  return await page.evaluate(
    (cfg) => {
      const sel = cfg.answerSel;
      const afterLabel = cfg.afterLabel;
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
      if (afterLabel) {
        const labels = [...document.querySelectorAll("h4.sr-only")].filter(
          (h) => /ChatGPT said/i.test(h.innerText || ""),
        );
        const last = labels[labels.length - 1];
        if (last && last.nextElementSibling)
          container = last.nextElementSibling;
      }
      if (!container) {
        for (const sel2 of sel.split(", ")) {
          const els = [...document.querySelectorAll(sel2)].filter(vis);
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

async function pageSignal(page) {
  return await page.evaluate((markers) => {
    const vis = (el) => el.offsetWidth > 0 && el.offsetHeight > 0;
    const mains = [...document.querySelectorAll("main")].filter(vis);
    const pick = mains[mains.length - 1] || document.body;
    const pageText = pick.innerText || "";
    const lower = pageText.toLowerCase();
    const stops = [...document.querySelectorAll("button, [role='button']")]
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
    return {
      limitHit: markers.some((m) => lower.includes(m)),
      streaming: stops > 0,
    };
  }, LIMIT_MARKERS);
}

// -------------------------------------------------- Claude raw SSE text

function parseClaudeSse(body) {
  let text = "";
  let model = null;
  let limit = null;
  for (const line of body.split("\n")) {
    if (!line.startsWith("data:")) continue;
    const raw = line.slice(5).trim();
    if (!raw) continue;
    let obj;
    try {
      obj = JSON.parse(raw);
    } catch (e) {
      continue;
    }
    if (obj.type === "content_block_delta" && obj.delta) {
      if (typeof obj.delta.text === "string") text += obj.delta.text;
    }
    if (obj.type === "message_start" && obj.message) {
      model = obj.message.model || model;
    }
    if (obj.type === "message_limit" && obj.message_limit) {
      const ml = obj.message_limit;
      limit = {
        type: ml.type,
        windows: ml.windows || null,
        resolved: ml.resolved || null,
      };
    }
  }
  return { text, model, limit };
}

// ------------------------------------------------------------------ run

const telemetry = {};
let completionRequests = [];

async function harvestEvents(page, turn) {
  let evs = [];
  try {
    evs = await page.events();
  } catch (e) {
    return;
  }
  for (const ev of evs) {
    if (ev.method !== "Network.responseReceived") continue;
    const p = ev.params;
    if (!p || !p.response) continue;
    const url = p.response.url || "";
    const rec = { requestId: p.requestId, url };

    if (/chatgpt\.com\/backend-api\/conversation/.test(url)) {
      try {
        const b = await page.cdp("Network.getResponseBody", {
          requestId: p.requestId,
        });
        const j = JSON.parse(b.body);
        const ml = j.model_limits || [];
        const used = ml
          .filter((x) => x.using_default_model_slug)
          .map((x) => x.using_default_model_slug);
        telemetry.chatgpt = {
          capturedAt: now(),
          blockedFeatures: (j.blocked_features || []).map((x) => ({
            name: x.name,
            limit: x.limit,
            resetsAfter: x.resets_after,
            description: x.description,
          })),
          modelLimits: ml,
          limitsProgress: j.limits_progress || [],
          // The model the account was actually served, so the results
          // name the thing they measured.
          servedModels: [...new Set(used)],
        };
      } catch (e) {}
    }
    if (/perplexity\.ai\/rest\/rate-limit\/status/.test(url)) {
      try {
        const b = await page.cdp("Network.getResponseBody", {
          requestId: p.requestId,
        });
        const j = JSON.parse(b.body);
        telemetry.perplexity = {
          capturedAt: now(),
          freeQueries: j.free_queries || null,
          modes: j.modes || null,
        };
      } catch (e) {}
    }
    if (/gemini\.google\.com/.test(url) && /batchexecute/.test(url)) {
      try {
        const b = await page.cdp("Network.getResponseBody", {
          requestId: p.requestId,
        });
        const body = b.body || "";
        const quota = body.match(/You've used all of your requests[^"]*/);
        // Gemini names the model it served in the request payload.
        const modelIds = [
          ...new Set(
            [...body.matchAll(/models\/([a-z0-9.-]+)/g)].map((m) => m[1]),
          ),
        ];
        const prev = telemetry.gemini || {};
        telemetry.gemini = {
          ...prev,
          capturedAt: now(),
          ...(quota ? { quotaMessage: quota[0] } : {}),
          ...(modelIds.length ? { servedModels: modelIds } : {}),
        };
      } catch (e) {}
    }
    if (/claude\.ai\/api\/organizations\/.*\/completion/.test(url)) {
      completionRequests.push(rec);
    }
  }
}

async function claudeRawText(page) {
  const last = completionRequests[completionRequests.length - 1];
  if (!last) return null;
  try {
    const b = await page.cdp("Network.getResponseBody", {
      requestId: last.requestId,
    });
    const parsed = parseClaudeSse(b.body || "");
    if (parsed.limit) telemetry.claude = { capturedAt: now(), ...parsed.limit };
    return parsed;
  } catch (e) {
    return null;
  }
}

async function composerHasText(page) {
  return await page.evaluate(() => {
    const el = document.activeElement;
    if (!el) return false;
    const t = (el.innerText || el.value || el.textContent || "").trim();
    return t.length > 0;
  });
}

// The name of the model the UI is currently set to. Every platform
// exposes it somewhere in the composer chrome; the selectors below are
// tried in order and the first non-empty match is recorded, so the
// results can name the thing they measured.
async function readModelPicker(page) {
  return await page.evaluate(() => {
    const vis = (el) => el.offsetWidth > 0 && el.offsetHeight > 0;
    const cands = [
      ...document.querySelectorAll(
        "[data-testid*='model-switcher'] button, " +
          "[data-testid*='model-picker'] button, " +
          "[data-testid='model-selector'] button, " +
          "button[aria-haspopup='menu'][aria-label*='odel'], " +
          "button[aria-label*='odel'], " +
          "div[data-testid*='model'] span, " +
          "mat-expansion-panel-header span, " +
          "div[class*='model-picker'] span, " +
          "div[class*='ModelPicker'] span",
      ),
    ].filter(vis);
    for (const el of cands) {
      const t = (el.innerText || "").trim().split("\n")[0].trim();
      if (t && t.length < 60) return t;
    }
    return "";
  });
}

async function sendPrompt(page, text) {
  const errors = [];
  let sent = false;
  const locators = [a.composer, ...(a.composerFallbacks || [])];
  for (const loc of locators) {
    try {
      await page.fill(loc, text);
      if (await composerHasText(page)) {
        sent = true;
        break;
      }
      errors.push("fill-empty:" + loc);
    } catch (e) {
      errors.push("fill:" + String(e).slice(0, 60));
    }
  }
  if (!sent) {
    try {
      await page.evaluate(() => {
        const el = document.querySelector(
          'div[contenteditable="true"], div[role="textbox"], textarea',
        );
        if (el) el.focus();
      });
      await page.keyboard.insertText(text);
      sent = await composerHasText(page);
      if (!sent) errors.push("insertText-empty");
    } catch (e) {
      errors.push("insert:" + String(e).slice(0, 60));
    }
  }
  // If the text never made it into the composer, the model would answer the
  // previous turn instead. Stop rather than record a bogus answer.
  if (!sent) return errors;
  await page.waitForTimeout(400);
  await page.keyboard.press("Enter");
  return errors;
}

async function waitForReply(page, timeoutMs) {
  const start = Date.now();
  let lastText = "";
  let stable = 0;
  while (Date.now() - start < timeoutMs) {
    await page.waitForTimeout(2000);
    const dom = await readDom(page);
    const sig = await pageSignal(page);
    // Compare the STRIPPED answer: a platform's status indicator (ChatGPT
    // renders "Writing" inside the answer container) can sit unchanged for
    // seconds and must not be mistaken for a finished reply.
    const text = stripChrome(dom.text, a.cut, a.dropFirst);
    if (sig.limitHit) return { dom, sig, limitHit: true, timedOut: false };
    if (!text) {
      stable = 0;
      lastText = "";
      continue;
    }
    // The platform's own stop button is the completion signal: while it is
    // on screen the reply is still streaming. Once it is gone and the text
    // has stopped changing, the answer is finished.
    if (sig.streaming) {
      stable = 0;
      lastText = text;
      continue;
    }
    if (text === lastText) {
      stable += 1;
      if (stable >= 1) return { dom, sig, limitHit: false, timedOut: false };
    } else {
      stable = 0;
      lastText = text;
    }
  }
  const dom = await readDom(page);
  const sig = await pageSignal(page);
  return { dom, sig, limitHit: sig.limitHit, timedOut: true };
}

async function openFresh(page) {
  await page.goto(a.url, { timeout: 60000 });
  await page.waitForTimeout(6000);
  if (a.newChat) {
    try {
      await page.click(a.newChat);
      await page.waitForTimeout(1500);
    } catch (e) {}
  }
}

// ------------------------------------------------------------------ main

// The task space to run in. The numeric id is stable across runs; the
// name is only used to create one if it is gone.
const SPACE_ID = 1;
const SPACE_NAME = "ai subscription benchmark runs";
let task;
const spaces = await listTaskSpaces();
const entry = spaces.find((s) => s.id === SPACE_ID);
if (!entry) {
  task = await taskSpace(SPACE_NAME);
} else if (entry.ownership === "user") {
  task = await claimTaskSpace(SPACE_ID);
} else if (entry.ownership === "agentDelegatedToUser") {
  task = await takeOverTaskSpace(SPACE_ID);
} else {
  task = await taskSpace(SPACE_ID);
}
console.log("space:", task.spaceId);
for (const p of await task.pages()) {
  try {
    await p.close();
  } catch (e) {}
}
const page = await task.newPage();
await page.cdp("Network.enable");
await page.goto(a.url, { timeout: 60000 });
await page.waitForTimeout(6000);

const meta = { platform: CONFIG.platform, capturedAt: now() };
console.log("meta:", JSON.stringify(meta));

for (const run of CONFIG.runs) {
  for (const taskId of CONFIG.tasks) {
    const turns = PROMPTS[taskId];
    // A capture that comes back empty is a harness failure, not a model
    // result, so retry it in a fresh chat before recording anything.
    let rec = null;
    for (let attempt = 1; attempt <= 3; attempt++) {
      await openFresh(page);
      completionRequests = [];
      rec = {
        platform: CONFIG.platform,
        task: taskId,
        run,
        attempt,
        startedAt: now(),
        turnLog: [],
      };
      let finalAnswer = "";
      let links = [];
      for (let t = 0; t < turns.length; t++) {
        const t0 = Date.now();
        const errs = await sendPrompt(page, turns[t]);
        if (errs.length && errs[errs.length - 1].includes("empty")) {
          rec.interrupted = "prompt not sent";
          rec.turnLog.push({
            turn: t + 1,
            promptChars: turns[t].length,
            ms: Date.now() - t0,
            limitHit: false,
            timedOut: false,
            errors: errs,
            answerLength: 0,
          });
          break;
        }
        const reply = await waitForReply(
          page,
          t === turns.length - 1 ? 150000 : 120000,
        );
        await harvestEvents(page, t);

        let answer = reply.dom.text || "";
        if (CONFIG.platform === "claude") {
          const raw = await claudeRawText(page);
          if (raw && raw.text) {
            answer = raw.text;
            if (raw.model) rec.model = raw.model;
          }
        }
        answer = stripChrome(answer, a.cut, a.dropFirst);
        links = reply.dom.links || [];
        const picked = await readModelPicker(page);
        if (picked) rec.model = picked;

        rec.turnLog.push({
          turn: t + 1,
          promptChars: turns[t].length,
          ms: Date.now() - t0,
          limitHit: reply.limitHit,
          timedOut: reply.timedOut,
          errors: errs,
          answerLength: answer.length,
        });
        finalAnswer = answer;
        if (reply.limitHit) {
          rec.interrupted = "usage limit";
          break;
        }
        if (reply.timedOut) {
          rec.interrupted = "still streaming at timeout";
          break;
        }
        if (t < turns.length - 1) await page.waitForTimeout(1200);
      }
      rec.completedAt = now();
      rec.answer = finalAnswer;
      rec.answerLength = finalAnswer.length;
      rec.links = links;
      rec.telemetry = telemetry;
      // A capture far shorter than the model's own earlier turns in the
      // same conversation is a DOM read that caught a fragment, not an
      // answer. Recording it would turn a harness bug into a model
      // failure, so it is retried instead.
      const earlier = rec.turnLog.slice(0, -1).map((t) => t.answerLength || 0);
      const prevMax = earlier.length ? Math.max(...earlier) : 0;
      if (prevMax > 40 && finalAnswer.length < prevMax * 0.2) {
        rec.interrupted = "fragment capture";
        rec.capturedText = finalAnswer;
      }
      if (rec.interrupted === "usage limit") break;
      if (
        finalAnswer.trim() &&
        rec.interrupted !== "still streaming at timeout" &&
        rec.interrupted !== "fragment capture"
      )
        break;
      console.log(
        `${CONFIG.platform} ${taskId} attempt${attempt} incomplete ` +
          `(len=${finalAnswerLength(rec)} ${rec.interrupted || "empty"}), retrying`,
      );
      await page.waitForTimeout(4000);
      if (attempt === 3) {
        // Out of retries: keep the last capture, but say plainly in the
        // record that it was a fragment so the scorer can exclude it.
        rec.interrupted = "fragment capture (3 attempts)";
      }
    }
    await fs.appendFile(OUT, JSON.stringify(rec) + "\n");
    console.log(
      `${CONFIG.platform} ${taskId} run${run} turns=${rec.turnLog.length} ` +
        `len=${finalAnswerLength(rec)} links=${(rec.links || []).length} ` +
        `ms=${rec.turnLog.reduce((s, x) => s + x.ms, 0)} ` +
        `flag=${rec.interrupted || "ok"}`,
    );
  }
}
function finalAnswerLength(rec) {
  return rec.answerLength;
}
console.log("DONE " + CONFIG.platform);
console.log("TELEMETRY " + JSON.stringify(telemetry).slice(0, 1500));
