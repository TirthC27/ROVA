import Link from "next/link";
import type { ReactNode } from "react";
import { DocPage } from "./DocPage";
import { loadLegalDoc, type Block, type Inline, type LegalDocName, type ListBlock } from "@/lib/legal";

/** Renders one legal document from content/legal/<name>.md inside the plain document shell. */
export function LegalPage({ name }: { name: LegalDocName }) {
  const doc = loadLegalDoc(name);
  return (
    <DocPage title={doc.title}>
      <LegalBlocks blocks={doc.blocks} />
    </DocPage>
  );
}

function Text({ c }: { c: Inline[] }): ReactNode {
  return c.map((n, i) => {
    if (n.t === "text") return n.v;
    if (n.t === "strong") return <strong key={i}><Text c={n.c} /></strong>;
    if (n.href.startsWith("/")) return <Link key={i} href={n.href}><Text c={n.c} /></Link>;
    const external = n.href.startsWith("https://");
    return <a key={i} href={n.href} rel={external ? "noopener noreferrer" : undefined}><Text c={n.c} /></a>;
  });
}

function List({ list }: { list: ListBlock }) {
  const items = list.items.map((it, i) => (
    <li key={i}>
      <Text c={it.c} />
      {it.sub ? <List list={it.sub} /> : null}
    </li>
  ));
  return list.ordered ? <ol start={list.start === 1 ? undefined : list.start}>{items}</ol> : <ul>{items}</ul>;
}

function render(b: Block, i: number, label: string) {
  switch (b.t) {
    case "heading":
      // Level 1 inside a document marks a part (Privacy Policy Part A, B, C); the page title is the only h1.
      if (b.level === 1) return <h2 key={i} id={b.id} className="doc__part"><Text c={b.c} /></h2>;
      if (b.level === 2) return <h2 key={i} id={b.id}><Text c={b.c} /></h2>;
      return <h3 key={i} id={b.id}><Text c={b.c} /></h3>;
    case "p":
      return <p key={i}><Text c={b.c} /></p>;
    case "list":
      return <List key={i} list={b} />;
    case "hr":
      return <hr key={i} />;
    case "quote":
      return <div key={i} className="doc__note" role="note"><LegalBlocks blocks={b.c} /></div>;
    case "table":
      if (!b.head) {
        // Header-less two-column table: the document details (version, dates, contact).
        return (
          <table key={i} className="doc__facts">
            <tbody>
              {b.rows.map((r, k) => (
                <tr key={k}><th scope="row"><Text c={r[0] ?? []} /></th>{r.slice(1).map((c, j) => <td key={j}><Text c={c} /></td>)}</tr>
              ))}
            </tbody>
          </table>
        );
      }
      return (
        <div key={i} className="doc__table" role="region" aria-label={label ? `Table: ${label}` : "Table"} tabIndex={0}>
          {/* Tables with many columns keep readable widths and scroll sideways on narrow screens. */}
          <table style={b.head.length > 3 ? { minWidth: `${b.head.length * 8.5}rem` } : undefined}>
            <thead><tr>{b.head.map((c, j) => <th key={j} scope="col"><Text c={c} /></th>)}</tr></thead>
            <tbody>{b.rows.map((r, k) => <tr key={k}>{r.map((c, j) => <td key={j}><Text c={c} /></td>)}</tr>)}</tbody>
          </table>
        </div>
      );
  }
}

function LegalBlocks({ blocks }: { blocks: Block[] }) {
  const out: ReactNode[] = [];
  let label = "";
  for (let i = 0; i < blocks.length; i++) {
    const b = blocks[i];
    if (b.t === "heading") label = b.text;
    if (b.t === "heading" && b.text === "Contents") {
      // The document's own contents list becomes the page's table of contents.
      const body: ReactNode[] = [];
      let j = i + 1;
      while (j < blocks.length && blocks[j].t !== "heading" && blocks[j].t !== "hr") {
        body.push(render(blocks[j], j, label));
        j++;
      }
      out.push(
        <nav key={i} className="doc__toc" aria-labelledby={b.id}>
          <h2 id={b.id}>Contents</h2>
          {body}
        </nav>,
      );
      i = j - 1;
      continue;
    }
    out.push(render(b, i, label));
  }
  return <>{out}</>;
}
