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

// Preserve source citations; executable URLs and image loading remain blocked.
export function citationText(text) {
  return String(text || "").replace(/\[([^\]]+)\]\([^\n)]*\)/gi, "$1")
    .replace(/https?:\/\/[^\s<>]+|www\.[^\s<>]+/gi, "")
    .replace(/^\s*(?:Rujukan|Sumber)\s*:\s*[;, .]*$/gmi, "").trim();
}

function AnswerLink({ href, children }) {
  const safeHref = safeWebUrl(href);
  return safeHref
    ? React.createElement("a", { href: safeHref, target: "_blank", rel: "noopener noreferrer" }, children)
    : React.createElement("span", null, children);
}

export function AnswerMarkdown({ children }) {
  return React.createElement(ReactMarkdown, {
    remarkPlugins: [remarkGfm],
    components: { a: AnswerLink, img: ({ alt }) => React.createElement("span", null, alt || "") },
  }, citationText(hideReasoning(children)));
}
