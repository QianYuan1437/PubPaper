"use strict";

const $ = selector => document.querySelector(selector);
const cards = [...document.querySelectorAll(".venue-card")];
const groups = [...document.querySelectorAll(".collection")];
const types = [...document.querySelectorAll("[data-type]")];
const views = [...document.querySelectorAll("[data-view]")];
const inputs = [$("#searchInput"), $("#topicFilter"), $("#statusFilter")];
const [query, topic, statusFilter] = inputs;
const message = $("#message");
const key = "PubPaper.saved.v1";
const systemTheme = matchMedia("(prefers-color-scheme: dark)");

function load(key) {
  try { return localStorage.getItem(key); } catch { return null; }
}

function persist(key, value) {
  try { localStorage.setItem(key, value); }
  catch { message.textContent = "浏览器限制了本地存储，本次偏好只在当前页面有效。"; }
}

function setTheme(preference) {
  const dark = preference ? preference === "dark" : systemTheme.matches;
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  $('meta[name="theme-color"]').content = dark ? "#141c1a" : "#f8f9f6";
  $("#theme").setAttribute("aria-label", dark ? "切换浅色模式" : "切换深色模式");
  $("#theme use").setAttribute("href", dark ? "#sun" : "#moon");
}

let preference = load("PubPaper.theme");
setTheme(preference);
systemTheme.addEventListener("change", () => setTheme(preference));
$("#theme").onclick = () => {
  preference = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  setTheme(preference);
  persist("PubPaper.theme", preference);
};

const saved = new Set((load(key) || "").split(",").filter(code =>
  cards.some(card => card.dataset.code === code)));
const normalize = s => s.normalize("NFKC").toLowerCase().replace(/[-‐‑–—]/g, "");
const rows = $("#venuesTableBody");
const entries = cards.map(card => {
  const { code, topics, search, entryType, status } = card.dataset;
  const group = card.closest(".collection");
  const label = group.getAttribute("aria-label");
  const tags = topics.split(" ");
  const directions = [...topic.options]
    .filter(option => tags.includes(option.value))
    .map(option => option.textContent);
  const title = card.querySelector("h3").textContent;
  const shortName = card.querySelector("h3 strong").textContent;
  const description = card.querySelector(".venue-desc").textContent;
  const text = normalize([title, description, search, topics, label, ...directions].join(" "));
  const save = document.createElement("button");
  save.className = "save";
  save.innerHTML = '<svg aria-hidden="true"><use href="#bookmark"/></svg>';
  save.setAttribute("aria-label", "收藏 " + shortName);
  card.append(save);

  // The static articles are the single source for both views, also usable without JS.
  const row = rows.insertRow();
  const heading = document.createElement("th");
  heading.scope = "row";
  heading.append(...Array.from(card.querySelector("h3").children, node => node.cloneNode(true)));
  row.append(heading);
  row.insertCell().textContent = label;
  row.insertCell().append(card.querySelector(".timing").cloneNode(true));
  row.insertCell().append(card.querySelector(".resources").cloneNode(true));
  const otherSave = save.cloneNode(true);
  row.insertCell().append(otherSave);
  row.dataset.status = status;
  const buttons = [save, otherSave];
  for (const button of buttons) {
    button.onclick = () => {
      if (!saved.delete(code)) saved.add(code);
      persist(key, [...saved].join(","));
      update();
      if (onlySaved && !saved.has(code)) {
        const visible = [...document.querySelectorAll((view === "cards" ? ".venue-card" : "tbody tr") + ":not([hidden]) .save")];
        const next = visible.find(item => button.compareDocumentPosition(item) & Node.DOCUMENT_POSITION_FOLLOWING);
        (next || visible.at(-1) || $("#noResults button")).focus();
      }
    };
  }
  return { card, row, buttons, code, shortName, topics: tags, text, entryType, status, group: group.id };
});

const conferences = entries.filter(item => item.entryType === "conference").length;
$("#summary").textContent = conferences + " 场会议与 " + (entries.length - conferences) + " 本期刊";
let type, view, onlySaved, ieee;

function readLocation() {
  const params = new URLSearchParams(location.search);
  const anchor = location.hash.slice(1);
  type = types.find(b => b.dataset.type === params.get("type"))?.dataset.type || "all";
  if (groups.some(g => g.id === anchor)) type = anchor;
  query.value = params.get("q") || "";
  for (const select of [topic, statusFilter]) {
    select.value = params.get(select.name);
    if (!select.value) select.value = "all";
  }
  onlySaved = params.get("saved") === "1";
  ieee = params.get("ieee") === "1";
  view = params.get("view") === "table" && !groups.some(g => g.id === anchor) ? "table" : "cards";
  update();
}

function syncLocation() {
  const url = new URL(location.href);
  url.hash = "";
  const state = { q: query.value.trim(), topic: topic.value, status: statusFilter.value, type,
    view: view === "table" && view, saved: onlySaved && "1", ieee: ieee && "1" };
  for (const [name, value] of Object.entries(state)) {
    if (!value || value === "all") url.searchParams.delete(name);
    else url.searchParams.set(name, value);
  }
  if (url.href !== location.href && location.protocol !== "file:") {
    try { history.replaceState(null, "", url); }
    catch { message.textContent = "浏览器限制了地址更新，仍可在此页筛选。"; }
  }
  update();
}

function update() {
  const words = normalize(query.value.trim()).split(/\s+/);
  let count = 0;
  for (const entry of entries) {
    const marked = saved.has(entry.code);
    const show = (type === "all" || type === entry.group || type === entry.entryType)
      && (topic.value === "all" || entry.topics.includes(topic.value))
      && (statusFilter.value === "all" || statusFilter.value === entry.status)
      && (!ieee || entry.topics.includes("ieee"))
      && (!onlySaved || marked)
      && words.every(word => entry.text.includes(word));
    entry.row.hidden = entry.card.hidden = !show;
    for (const button of entry.buttons) {
      button.setAttribute("aria-pressed", marked);
      button.title = (marked ? "取消收藏 " : "收藏 ") + entry.shortName;
    }
    if (show) count++;
  }
  for (const group of groups) group.hidden = !group.querySelector(".venue-card:not([hidden])");
  for (const b of types) b.setAttribute("aria-pressed", b.dataset.type === type);
  for (const b of views) b.setAttribute("aria-pressed", b.dataset.view === view);
  $("#resultCount").textContent = count;
  $("#savedCount").textContent = saved.size;
  $("#saved").setAttribute("aria-pressed", onlySaved);
  $("#ieee").setAttribute("aria-pressed", ieee);
  $("#cardsView").hidden = !count || view !== "cards";
  $("#tableViewSection").hidden = !count || view !== "table";
  $("#noResults").hidden = count > 0;
  const isEmpty = onlySaved && !saved.size;
  $("#noResults h2").textContent = isEmpty ? "还没有收藏" : "没有符合条件的条目";
  $("#noResults p").textContent = isEmpty ? "点击条目上的书签图标，即可保存在这个浏览器里。" : "试试缩写或更少的条件。";
  $(".toolbar [data-reset]").hidden = !(onlySaved || ieee || query.value || type !== "all"
    || topic.value !== "all" || statusFilter.value !== "all");
}

for (const control of inputs) control.oninput = syncLocation;
for (const b of types) b.onclick = () => { type = b.dataset.type; syncLocation(); };
for (const b of views) b.onclick = () => { view = b.dataset.view; syncLocation(); };
$("#saved").onclick = () => { onlySaved = !onlySaved; syncLocation(); };
$("#ieee").onclick = () => { ieee = !ieee; syncLocation(); };
for (const button of document.querySelectorAll("[data-reset]")) {
  button.onclick = () => {
    type = topic.value = statusFilter.value = "all";
    onlySaved = ieee = false;
    query.value = "";
    syncLocation();
    query.focus();
  };
}
document.addEventListener("keydown", event => {
  if (event.isComposing || event.metaKey || event.ctrlKey || event.altKey || inputs.includes(event.target)) return;
  if (event.key === "/") {
    event.preventDefault();
    query.focus();
    query.select();
  }
});
window.addEventListener("popstate", readLocation);
readLocation();
for (const control of document.querySelectorAll(".tools, #saved, #theme")) control.hidden = false;
