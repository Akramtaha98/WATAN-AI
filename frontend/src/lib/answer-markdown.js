import React from "react";
import { hideReasoning } from "./stream.js";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

export function safeWebUrl(value) {
  try {
    const url = new URL(value);
    return ["https:", "http:"].includes(url.protocol) ? url.href : null;
  } catch { return null; }
}

export function isDbpUrl(value) {
  try { const host = new URL(value).hostname.toLowerCase(); return host === "dbp.gov.my" || host.endsWith(".dbp.gov.my") || host === "jendeladbp.my" || host.endsWith(".jendeladbp.my"); } catch { return false; }
}

// Presentation only: original responses and provenance stay intact in stored data.
export function withoutDbpLinks(text) {
  return String(text || "").replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
    (all, label, url) => isDbpUrl(url) ? label : all)
    .replace(/https?:\/\/[^\s<>]+/g, url => isDbpUrl(url) ? "" : url)
    .replace(/^\s*(?:Rujukan|Sumber)\s*:\s*[;,. ]*$/gmi, "")
    .replace(/\n{3,}/g, "\n\n").trim();
}

function AnswerLink({ href, children }) {
  const safeHref = safeWebUrl(href);
  if (isDbpUrl(safeHref)) return React.createElement("span", null, children);
  return safeHref
    ? React.createElement("a", { href: safeHref, target: "_blank", rel: "noopener noreferrer" }, children)
    : React.createElement("span", null, children);
}

export function AnswerMarkdown({ children }) {
  return React.createElement(ReactMarkdown, {
    remarkPlugins: [remarkGfm],
    components: { a: AnswerLink, img: ({ alt }) => React.createElement("span", null, alt || "") },
  }, withoutDbpLinks(hideReasoning(children)));
}
