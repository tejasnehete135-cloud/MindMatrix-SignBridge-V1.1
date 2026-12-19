const SECTION_PATTERN = /^#{1,6}\s+|^(?:[🇮🇳🔢🔤🖐️✋].{0,120}(?:alphabet|number|sign|sentence|gesture|lesson|poem))/iu;
const HEADING_PATTERN = /^#{1,6}\s+(.+)$/u;
const ENTRY_PATTERN = /^(.{1,90}?)\s+[—–]\s+(.+)$/u;
const NUMBERED_ENTRY_PATTERN = /^(?:\d+[.)]\s+\S|word\s+\d+:|line\s+\d+:)/iu;
const SECTION_NAME_PATTERN = /alphabet|number|basic|sentence|vocabulary|lesson|poem|family|relation|daily|emergency|greeting|response|need|movement|direction|time|emotion|public|health|safety|bank|transport|police|phrase|marathi|hindi|english|स्वर|व्यंजन|संयुक्ताक्षर|अंक|वाक्य/iu;

function topicFor(section) {
  if (/alphabet|letter|vowel|consonant|अक्षर|स्वर|व्यंजन|संयुक्ताक्षर/iu.test(section)) return "Alphabet & letters";
  if (/number|अंक|संख्या/iu.test(section)) return "Numbers";
  if (/bank/iu.test(section)) return "Banking";
  if (/transport|travel/iu.test(section)) return "Transport";
  if (/health|safety|police|emergency/iu.test(section)) return "Health & safety";
  if (/family|relation/iu.test(section)) return "Family & people";
  if (/sentence|phrase|poem|lesson|वाक्य/iu.test(section)) return "Sentences & lessons";
  return "Everyday vocabulary";
}

function isPlainHeading(block) {
  const line = block.split("\n", 1)[0].trim();
  if (!line || line.length > 100 || line.includes("—") || line.includes("–") || line.includes(":")) return false;
  if (/^\d+[.)]?$/u.test(line) || /[.!?।:]$/u.test(line)) return false;
  return block.indexOf("\n") === -1 && SECTION_NAME_PATTERN.test(line);
}

function startsEntry(block) {
  const first = block.split("\n", 1)[0].trim();
  return ENTRY_PATTERN.test(first)
    || NUMBERED_ENTRY_PATTERN.test(first)
    || /^\d+$/u.test(first)
    || /^\p{Script=Devanagari}.{2,100}[।.!?]$/u.test(first);
}

export function parseReference(text) {
  const entries = [];
  let section = "General notes";
  let current = null;
  const flush = () => {
    if (!current) return;
    current.description = current.description.trim();
    current.id = String(entries.length) + ":" + current.section + ":" + current.term;
    entries.push(current);
    current = null;
  };

  for (const rawBlock of String(text || "").replace(/\r\n?/gu, "\n").split(/\n\s*\n/u)) {
    const block = rawBlock.trim();
    if (!block) continue;
    const first = block.split("\n", 1)[0].trim();
    const markdownHeading = first.match(HEADING_PATTERN);
    if (markdownHeading || SECTION_PATTERN.test(first) || isPlainHeading(block)) {
      flush();
      section = (markdownHeading?.[1] || first).replace(/^[^\p{L}\p{N}]+/u, "").trim();
      continue;
    }
    if (startsEntry(block)) {
      flush();
      const match = first.match(ENTRY_PATTERN);
      const term = (match?.[1] || first).replace(/^\d+[.)]\s*/u, "").trim();
      const opening = match?.[2] || "";
      current = {
        section: topicFor(section),
        sourceSection: section,
        term,
        description: [opening, ...block.split("\n").slice(1)].filter(Boolean).join("\n"),
      };
      continue;
    }
    if (current) {
      current.description += (current.description ? "\n" : "") + block;
    } else {
      current = { section: topicFor(section), sourceSection: section, term: section, description: block };
    }
  }
  flush();
  return entries;
}

export function filterEntries(entries, query = "", section = "") {
  const needle = String(query).trim().toLocaleLowerCase();
  return entries.filter((entry) => {
    if (section && entry.section !== section) return false;
    if (!needle) return true;
    return (entry.term + "\n" + entry.description + "\n" + entry.section)
      .toLocaleLowerCase()
      .includes(needle);
  });
}

function readReviewed() {
  try {
    const parsed = JSON.parse(localStorage.getItem("signbridge.signlang-reviewed") || "[]");
    return new Set(Array.isArray(parsed) ? parsed.filter((item) => typeof item === "string") : []);
  } catch {
    return new Set();
  }
}

export async function initializeDictionary(root = document) {
  const search = root.querySelector("#dictionarySearch");
  const sectionFilter = root.querySelector("#dictionarySection");
  const list = root.querySelector("#dictionaryResults");
  const resultStatus = root.querySelector("#dictionaryStatus");
  const practiceTerm = root.querySelector("#practiceTerm");
  const practiceNote = root.querySelector("#practiceNote");
  const revealButton = root.querySelector("#revealPracticeNote");
  const nextButton = root.querySelector("#nextPracticeNote");
  const reviewedStatus = root.querySelector("#reviewedCount");
  let entries = [];
  let visible = [];
  let currentPractice = null;
  const reviewed = readReviewed();

  const saveReviewed = () => {
    try {
      localStorage.setItem("signbridge.signlang-reviewed", JSON.stringify([...reviewed]));
    } catch {
      resultStatus.textContent = "Study progress is temporary in this browser session.";
    }
    reviewedStatus.textContent = reviewed.size + " notes reviewed on this device.";
  };

  function renderResults() {
    visible = filterEntries(entries, search.value, sectionFilter.value);
    list.replaceChildren();
    const shown = visible.slice(0, 100);
    for (const entry of shown) {
      const card = document.createElement("article");
      card.className = "dictionary-entry";
      const heading = document.createElement("div");
      heading.className = "dictionary-entry-heading";
      const title = document.createElement("h3");
      title.textContent = entry.term;
      const category = document.createElement("span");
      category.className = "dictionary-category";
      category.textContent = entry.sourceSection || entry.section;
      heading.append(title, category);
      card.append(heading);
      if (entry.description) {
        const note = document.createElement("p");
        note.textContent = entry.description;
        card.append(note);
      }
      const review = document.createElement("button");
      review.type = "button";
      review.className = "chip-btn review-note";
      review.setAttribute("aria-pressed", String(reviewed.has(entry.id)));
      review.textContent = reviewed.has(entry.id) ? "Reviewed" : "Mark reviewed";
      review.addEventListener("click", () => {
        if (reviewed.has(entry.id)) reviewed.delete(entry.id);
        else reviewed.add(entry.id);
        review.setAttribute("aria-pressed", String(reviewed.has(entry.id)));
        review.textContent = reviewed.has(entry.id) ? "Reviewed" : "Mark reviewed";
        saveReviewed();
      });
      card.append(review);
      list.append(card);
    }
    resultStatus.textContent = visible.length > 100
      ? "Showing 100 of " + visible.length + " notes. Refine your search to see more."
      : visible.length + " reference notes.";
  }

  function drawPracticeNote() {
    const pool = visible.length ? visible : entries;
    if (!pool.length) return;
    currentPractice = pool[Math.floor(Math.random() * pool.length)];
    practiceTerm.textContent = currentPractice.term;
    practiceNote.textContent = "Think of the sign or fingerspelling before revealing the imported note.";
    practiceNote.hidden = true;
    revealButton.disabled = false;
    revealButton.textContent = "Reveal note";
  }

  try {
    const response = await fetch("./data/signlang-reference.txt");
    if (!response.ok) throw new Error("Reference file returned " + response.status + ".");
    entries = parseReference(await response.text());
    const sections = [...new Set(entries.map((entry) => entry.section))];
    sectionFilter.replaceChildren(new Option("All topics", ""));
    for (const topic of sections) sectionFilter.add(new Option(topic, topic));
    renderResults();
    drawPracticeNote();
    saveReviewed();
  } catch (error) {
    resultStatus.textContent = error.message || "Could not load the supplied ISL notes.";
    list.replaceChildren();
    practiceTerm.textContent = "Notes unavailable";
  }

  search.addEventListener("input", renderResults);
  sectionFilter.addEventListener("change", () => {
    renderResults();
    if (visible.length) drawPracticeNote();
  });
  revealButton.addEventListener("click", () => {
    if (!currentPractice) return;
    practiceNote.textContent = currentPractice.description || currentPractice.section;
    practiceNote.hidden = false;
    revealButton.disabled = true;
    revealButton.textContent = "Note revealed";
  });
  nextButton.addEventListener("click", drawPracticeNote);
}
