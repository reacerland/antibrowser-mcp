"""Accessibility snapshot: JS-based DOM walk + indexed text + locator map.

The JS walks the DOM, filters to interesting roles that are visible, assigns
a running `data-ab-idx` attribute, and returns a JSON array. Python then
builds:
- a human-readable indented tree text
- a dict[int, NodeInfo] mapping the visible index → metadata + CSS selector

Locators in tools.py use `[data-ab-idx='N']` to resolve an index to an
element without ambiguity.
"""
from __future__ import annotations

from typing import Any

# ARIA roles we expose to the LLM. Other roles (generic, none, list, listitem,
# etc.) are skipped to keep token usage low.
INTERESTING_ROLES: frozenset[str] = frozenset({
    "link", "button", "combobox", "textbox", "searchbox",
    "checkbox", "radio", "slider", "switch", "menuitem",
    "tab", "heading", "region", "banner", "main",
    "navigation", "contentinfo", "form",
})

MAX_NODES = 50


def dedupe_nodes(nodes: list[dict]) -> list[dict]:
    """Drop nodes with duplicate (role, name), keeping the first occurrence."""
    seen: set[tuple[str, str]] = set()
    out: list[dict] = []
    for n in nodes:
        key = (n["role"], n.get("name", ""))
        if key in seen:
            continue
        seen.add(key)
        out.append(n)
    return out


def build_index(nodes_json: list[dict]) -> tuple[str, dict[int, dict]]:
    """Build (text, idx_map) from raw JS-returned node list.

    - Truncates to MAX_NODES, appending a notice.
    - Indexes start at 1.
    - Each idx_map entry has: role, name, value?, level?, locator_key.
    """
    deduped = dedupe_nodes(nodes_json)
    truncated = len(deduped) > MAX_NODES
    nodes = deduped[:MAX_NODES]

    idx_map: dict[int, dict] = {}
    lines: list[str] = []
    for i, n in enumerate(nodes, start=1):
        entry: dict[str, Any] = {
            "role": n["role"],
            "name": n.get("name", ""),
            "locator_key": f"[data-ab-idx='{i}']",
        }
        if "value" in n:
            entry["value"] = n["value"]
        if "level" in n:
            entry["level"] = n["level"]
        idx_map[i] = entry

        parts: list[str] = [f"[{i}]", n["role"], f'"{n.get("name", "")}"']
        if "level" in n:
            parts.append(f"(level={n['level']})")
        if "value" in n:
            parts.append(f"[value={n['value']}]")
        lines.append(" ".join(parts))

    body = "\n".join(lines)
    if truncated:
        body += f"\n... ({len(deduped) - MAX_NODES} more hidden, scroll or refine)"
    return body, idx_map


COLLECT_NODES_JS = r"""
() => {
  const INTERESTING = new Set([
    "link","button","combobox","textbox","searchbox","checkbox","radio",
    "slider","switch","menuitem","tab","heading","region","banner","main",
    "navigation","contentinfo","form"
  ]);
  document.querySelectorAll('[data-ab-idx]').forEach(el => el.removeAttribute('data-ab-idx'));

  function roleOf(el) {
    const explicit = el.getAttribute('role');
    if (explicit) return explicit.toLowerCase();
    const tag = el.tagName.toLowerCase();
    const map = {
      a: 'link', button: 'button', input: null, select: 'combobox',
      textarea: 'textbox', h1: 'heading', h2: 'heading', h3: 'heading',
      h4: 'heading', h5: 'heading', h6: 'heading', header: 'banner',
      footer: 'contentinfo', main: 'main', nav: 'navigation', section: 'region',
      form: 'form'
    };
    if (tag === 'input') {
      const t = (el.type || 'text').toLowerCase();
      if (t === 'checkbox' || t === 'radio' || t === 'range') return t;
      if (t === 'search') return 'searchbox';
      return 'textbox';
    }
    return map[tag] || null;
  }

  function nameOf(el, role) {
    if (el.hasAttribute('aria-label')) return el.getAttribute('aria-label').trim();
    if (el.hasAttribute('aria-labelledby')) {
      const labelledby = el.getAttribute('aria-labelledby');
      const parts = labelledby.split(/\s+/).map(id => document.getElementById(id)).filter(Boolean);
      if (parts.length) return parts.map(p => p.textContent.trim()).join(' ');
    }
    if (el.id) {
      const lbl = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (lbl) return lbl.textContent.trim();
    }
    if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.tagName === 'SELECT') {
      const parent = el.closest('label');
      if (parent) {
        const txt = parent.textContent.trim();
        if (txt) return txt;
      }
      if (el.placeholder) return el.placeholder;
    }
    if (role === 'heading') return (el.textContent || '').trim();
    if (el.title) return el.title;
    const txt = (el.textContent || '').trim();
    return txt ? txt.slice(0, 200) : '';
  }

  function isVisible(el) {
    if (!el.isConnected) return false;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none') return false;
    if (parseFloat(cs.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) return false;
    return true;
  }

  const out = [];
  let i = 0;
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT, {
    acceptNode(el) {
      const role = roleOf(el);
      // SKIP (not REJECT) so we still descend into the subtree of role-less
      // containers like <ul>/<div>.
      if (!role || !INTERESTING.has(role)) return NodeFilter.FILTER_SKIP;
      // Hidden elements reject their whole subtree.
      return isVisible(el) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT;
    }
  });
  while (walker.nextNode()) {
    const el = walker.currentNode;
    const role = roleOf(el);
    if (!role) continue;
    i++;
    el.setAttribute('data-ab-idx', String(i));
    const entry = { role, name: nameOf(el, role) };
    if (role === 'heading') {
      entry.level = Number(el.tagName.substring(1));
    }
    if (role === 'combobox' || role === 'textbox' || role === 'searchbox') {
      entry.value = el.value || '';
    }
    if (role === 'checkbox' || role === 'radio' || role === 'switch') {
      entry.value = el.checked ? 'checked' : 'unchecked';
    }
    out.push(entry);
  }
  return out;
}
"""


async def capture_from_page(page) -> tuple[str, dict[int, dict]]:
    """Run JS on the page, build index, return (text, idx_map).

    Side effect on the page: interactive elements get a `data-ab-idx`
    attribute assigned. Calling this again resets previous assignments.
    """
    raw = await page.evaluate(COLLECT_NODES_JS)
    return build_index(raw)
