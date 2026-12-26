import fs from "node:fs";
import path from "node:path";

/**
 * Legal documents are published from the Markdown files in content/legal, one file per route, so each text exists once.
 * This reads them at build time and parses the small Markdown subset they use: headings, paragraphs, bold, links,
 * bullet and numbered lists (nested by two spaces), tables, block quotes and rules.
 */
export const LEGAL_DOCS = ["terms", "privacy", "refunds", "community-guidelines", "delete-account", "contact"] as const;
export type LegalDocName = (typeof LEGAL_DOCS)[number];

export type Inline =
  | { t: "text"; v: string }
  | { t: "strong"; c: Inline[] }
  | { t: "link"; href: string; c: Inline[] };

export type ListItem = { c: Inline[]; sub?: ListBlock };
export type ListBlock = { t: "list"; ordered: boolean; start: number; items: ListItem[] };
export type Block =
  | { t: "heading"; level: number; id: string; text: string; c: Inline[] }
  | { t: "p"; c: Inline[] }
  | ListBlock
  | { t: "table"; head: Inline[][] | null; rows: Inline[][][] }
  | { t: "quote"; c: Block[] }
  | { t: "hr" };

export type LegalDoc = { title: string; blocks: Block[] };

/** GitHub-style heading anchors, so the drafts' "#24-your-rights" links resolve unchanged. */
export function slug(text: string): string {
  return text.toLowerCase().replace(/[^\p{L}\p{N}\s_-]/gu, "").replace(/ /g, "-");
}

const INLINE = /\*\*(.+?)\*\*|\[([^\]]+)\]\(([^)\s]+)\)/g;
const AUTO = /(https:\/\/[^\s<>()]+[^\s<>().,;:!?])|([A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})/g;

function autolink(text: string): Inline[] {
  const out: Inline[] = [];
  let last = 0;
  for (const m of text.matchAll(AUTO)) {
    if (m.index > last) out.push({ t: "text", v: text.slice(last, m.index) });
    const href = m[1] ?? `mailto:${m[2]}`;
    out.push({ t: "link", href, c: [{ t: "text", v: m[0] }] });
    last = m.index + m[0].length;
  }
  if (last < text.length) out.push({ t: "text", v: text.slice(last) });
  return out;
}

export function inline(src: string, links = true): Inline[] {
  const out: Inline[] = [];
  let last = 0;
  const text = (s: string) => (links ? autolink(s) : [{ t: "text" as const, v: s }]);
  for (const m of src.matchAll(INLINE)) {
    if (m.index > last) out.push(...text(src.slice(last, m.index)));
    if (m[1] !== undefined) out.push({ t: "strong", c: inline(m[1], links) });
    else out.push({ t: "link", href: m[3], c: inline(m[2], false) });
    last = m.index + m[0].length;
  }
  if (last < src.length) out.push(...text(src.slice(last)));
  return out;
}

export function plain(c: Inline[]): string {
  return c.map((n) => (n.t === "text" ? n.v : plain(n.c))).join("");
}

const LIST = /^( *)([-*]|\d+\.) +(.*)$/;
const cells = (line: string) => line.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((s) => s.trim());

function parseList(lines: string[], i: number, indent: number): [ListBlock, number] {
  const first = LIST.exec(lines[i])!;
  const ordered = /\d/.test(first[2]);
  const list: ListBlock = { t: "list", ordered, start: ordered ? parseInt(first[2], 10) : 1, items: [] };
  while (i < lines.length) {
    const m = LIST.exec(lines[i]);
    if (!m) {
      // A plain line straight after an item continues it.
      if (lines[i].trim() && list.items.length && !/^(#|>|\||---)/.test(lines[i].trim())) {
        const item = list.items[list.items.length - 1];
        item.c.push({ t: "text", v: " " }, ...inline(lines[i].trim()));
        i++;
        continue;
      }
      break;
    }
    const level = m[1].length;
    if (level < indent) break;
    if (level > indent) {
      const [sub, next] = parseList(lines, i, level);
      list.items[list.items.length - 1].sub = sub;
      i = next;
      continue;
    }
    list.items.push({ c: inline(m[3]) });
    i++;
  }
  return [list, i];
}

export function parse(md: string): Block[] {
  const lines = md.split(/\r?\n/);
  const blocks: Block[] = [];
  const used = new Map<string, number>();
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    const trimmed = line.trim();
    if (!trimmed) { i++; continue; }
    const h = /^(#{1,6}) +(.*)$/.exec(trimmed);
    if (h) {
      const c = inline(h[2], false);
      const text = plain(c);
      let id = slug(text);
      const n = used.get(id) ?? 0;
      used.set(id, n + 1);
      if (n) id = `${id}-${n}`;
      blocks.push({ t: "heading", level: h[1].length, id, text, c });
      i++;
      continue;
    }
    if (/^-{3,}$/.test(trimmed)) { blocks.push({ t: "hr" }); i++; continue; }
    if (trimmed.startsWith(">")) {
      const inner: string[] = [];
      while (i < lines.length && lines[i].trim().startsWith(">")) inner.push(lines[i++].trim().replace(/^> ?/, ""));
      blocks.push({ t: "quote", c: parse(inner.join("\n")) });
      continue;
    }
    if (trimmed.startsWith("|")) {
      const rowsSrc: string[] = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) rowsSrc.push(lines[i++]);
      const head = cells(rowsSrc[0]);
      const body = rowsSrc.slice(2).map((r) => cells(r).map((c) => inline(c)));
      blocks.push({ t: "table", head: head.every((c) => !c) ? null : head.map((c) => inline(c)), rows: body });
      continue;
    }
    if (LIST.test(line)) {
      const [list, next] = parseList(lines, i, LIST.exec(line)![1].length);
      blocks.push(list);
      i = next;
      continue;
    }
    const para: string[] = [];
    while (i < lines.length && lines[i].trim() && !/^(#{1,6} |>|\||-{3,}$)/.test(lines[i].trim()) && !LIST.test(lines[i])) {
      para.push(lines[i++].trim());
    }
    blocks.push({ t: "p", c: inline(para.join(" ")) });
  }
  return blocks;
}

/** Contents entries written as plain text ("1. Our refund policy in brief") link to the heading they name. */
function linkContents(blocks: Block[]) {
  const at = blocks.findIndex((b) => b.t === "heading" && b.text === "Contents");
  if (at < 0) return;
  const ids = new Map(blocks.flatMap((b) => (b.t === "heading" ? [[b.text, b.id] as const] : [])));
  const link = (c: Inline[], ...labels: string[]): Inline[] => {
    const id = labels.map((l) => ids.get(l)).find(Boolean);
    return id && c.every((n) => n.t !== "link") ? [{ t: "link", href: `#${id}`, c }] : c;
  };
  const walk = (l: ListBlock) =>
    l.items.forEach((it, k) => {
      const label = plain(it.c);
      it.c = l.ordered ? link(it.c, `${l.start + k}. ${label}`, label) : link(it.c, label);
      if (it.sub) walk(it.sub);
    });
  for (let i = at + 1; i < blocks.length && blocks[i].t !== "heading" && blocks[i].t !== "hr"; i++) {
    const b = blocks[i];
    if (b.t === "list") walk(b);
    else if (b.t === "p") b.c = link(b.c, plain(b.c));
  }
}

/** Reads and parses one document. The first level-1 heading is the page title. */
export function loadLegalDoc(name: LegalDocName): LegalDoc {
  const md = fs.readFileSync(path.join(process.cwd(), "content", "legal", `${name}.md`), "utf8");
  const blocks = parse(md);
  linkContents(blocks);
  const at = blocks.findIndex((b) => b.t === "heading" && b.level === 1);
  const title = at >= 0 ? (blocks[at] as { text: string }).text : name;
  return { title, blocks: at >= 0 ? blocks.filter((_, k) => k !== at) : blocks };
}
