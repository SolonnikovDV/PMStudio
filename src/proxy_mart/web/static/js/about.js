(function initAboutPage() {
  if (typeof globalThis.mermaid === "undefined") {
    return;
  }

  globalThis.mermaid.initialize({
    startOnLoad: true,
    theme: "neutral",
    securityLevel: "strict",
    flowchart: { htmlLabels: true, useMaxWidth: true },
    sequence: { useMaxWidth: true },
  });
})();
