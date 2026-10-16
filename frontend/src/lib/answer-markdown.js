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
  }, hideReasoning(children));
}
