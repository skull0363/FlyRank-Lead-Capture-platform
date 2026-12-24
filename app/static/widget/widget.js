/* Lead Capture widget bundle. Loaded by /v1/loader.js; never pasted into pages directly. */
(function () {
  "use strict";

  // If the bundle already ran on this page, the queue is an object, not an array.
  if (window.__leadCaptureQueue && !Array.isArray(window.__leadCaptureQueue)) return;

  var STYLE = [
    ":host { all: initial; display: block; font-family: system-ui, -apple-system, sans-serif; }",
    ".lc { box-sizing: border-box; max-width: 420px; padding: 20px; border-radius: 12px;",
    "      border: 1px solid #d7dce3; background: #ffffff; color: #1d2330; line-height: 1.4; }",
    ".lc.dark { background: #1d2330; color: #f3f5f8; border-color: #3a4252; }",
    "h2 { margin: 0 0 6px; font-size: 20px; }",
    "p { margin: 0 0 14px; font-size: 14px; }",
    ".field { margin-bottom: 12px; }",
    "label { display: block; font-size: 14px; font-weight: 600; margin-bottom: 4px; }",
    "input, textarea { box-sizing: border-box; width: 100%; padding: 9px 10px; font: inherit;",
    "  font-size: 15px; border: 1px solid #b8c0cc; border-radius: 8px; background: #fff; color: #1d2330; }",
    "textarea { min-height: 90px; resize: vertical; }",
    "input[aria-invalid=true], textarea[aria-invalid=true] { border-color: #c62828; }",
    ".error { display: block; min-height: 1em; color: #c62828; font-size: 13px; margin-top: 3px; }",
    ".dark .error { color: #ff8a80; }",
    "button { width: 100%; padding: 10px; font: inherit; font-size: 15px; font-weight: 600;",
    "  border: 0; border-radius: 8px; background: #2f5bea; color: #fff; cursor: pointer; }",
    "button[disabled] { opacity: 0.6; cursor: default; }",
    ".status { margin: 10px 0 0; font-size: 14px; }",
    ".success { font-size: 16px; font-weight: 600; margin: 0; }",
    // The honeypot: off-screen (not display:none, which some bots check for).
    ".hp { position: absolute; left: -10000px; top: auto; width: 1px; height: 1px; overflow: hidden; }",
  ].join("\n");

  var FIELD_MESSAGES = {
    required: "This field is required.",
    invalid_email: "Please enter a valid email address.",
    too_long: "This is too long.",
    unknown_field: "This field isn't part of the form.",
  };

  // Build elements safely: text is always set with textContent, never parsed as HTML.
  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      var v = attrs[k];
      if (v === false || v == null) return;
      if (k === "text") node.textContent = v;
      else node.setAttribute(k, v === true ? "" : String(v));
    });
    (children || []).forEach(function (c) { if (c) node.appendChild(c); });
    return node;
  }

  function newKey() {
    if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
    var bytes = new Uint8Array(16);
    crypto.getRandomValues(bytes);
    return Array.prototype.map.call(bytes, function (b) { return ("0" + b.toString(16)).slice(-2); }).join("");
  }

  // A constructed stylesheet isn't an inline <style>, so a host page's strict
  // Content-Security-Policy (style-src without 'unsafe-inline') doesn't block it.
  var sharedSheet = null;
  function applyStyles(root) {
    if ("adoptedStyleSheets" in root && typeof CSSStyleSheet === "function") {
      try {
        if (!sharedSheet) {
          sharedSheet = new CSSStyleSheet();
          sharedSheet.replaceSync(STYLE);
        }
        root.adoptedStyleSheets = [sharedSheet];
        return;
      } catch (e) { /* older browsers: fall back to a <style> element */ }
    }
    root.appendChild(el("style", { text: STYLE }));
  }

  function mount(job) {
    if (!job || !job.widgetKey || !job.host) {
      console.warn("[lead-capture] missing data-widget-key on the embed snippet");
      return;
    }
    var root = job.host.attachShadow({ mode: "open" });
    applyStyles(root);
    var base = job.api + "/v1/w/" + encodeURIComponent(job.widgetKey);

    // In the dashboard preview, always revalidate so a saved change shows immediately.
    fetch(base + "/config", { cache: job.preview ? "no-cache" : "default" })
      .then(function (res) {
        if (!res.ok) throw new Error("HTTP " + res.status);
        return res.json();
      })
      .then(function (config) { render(root, config, base, job.preview); })
      .catch(function (err) {
        console.warn("[lead-capture] widget " + job.widgetKey + " could not load: " + err.message);
      });
  }

  function render(root, config, base, preview) {
    var startedAt = performance.now();
    var idempotencyKey = newKey(); // reused if the visitor retries the same submission
    var inputs = {};
    var errors = {};

    var fieldNodes = config.fields.map(function (field) {
      var id = "lc-" + field.name; // safe: IDs are scoped to this shadow root
      var attrs = { id: id, name: field.name, required: !!field.required,
                    "aria-describedby": id + "-error" };
      var input;
      if (field.type === "textarea") {
        input = el("textarea", attrs);
      } else {
        attrs.type = field.type === "email" ? "email" : "text";
        if (field.type === "email") attrs.autocomplete = "email";
        input = el("input", attrs);
      }
      inputs[field.name] = input;
      errors[field.name] = el("span", { id: id + "-error", "class": "error" });
      return el("div", { "class": "field" }, [
        el("label", { "for": id, text: field.label + (field.required ? " *" : "") }),
        input,
        errors[field.name],
      ]);
    });

    var honeypot = el("input", { type: "text", name: "website", tabindex: "-1", autocomplete: "off" });
    var button = el("button", { type: "submit", disabled: !!preview,
                                text: preview ? "Preview: submissions are off" : config.button_text });
    var status = el("p", { "class": "status", "aria-live": "polite" });
    var form = el("form", { novalidate: true }, fieldNodes.concat([
      el("div", { "class": "hp", "aria-hidden": "true" }, [
        el("label", { text: "Website" }), honeypot,
      ]),
      button,
      status,
    ]));

    var theme = config.display_options && config.display_options.theme === "dark" ? " dark" : "";
    var card = el("div", { "class": "lc" + theme }, [
      el("h2", { text: config.title }),
      config.description ? el("p", { text: config.description }) : null,
      form,
    ]);
    root.appendChild(card);

    function clearErrors() {
      Object.keys(errors).forEach(function (name) {
        errors[name].textContent = "";
        inputs[name].removeAttribute("aria-invalid");
      });
      status.textContent = "";
    }

    form.addEventListener("submit", function (event) {
      event.preventDefault();
      if (preview) return;
      clearErrors();
      button.disabled = true;

      var data = {};
      Object.keys(inputs).forEach(function (name) { data[name] = inputs[name].value; });
      var body = { data: data, elapsed_ms: Math.round(performance.now() - startedAt) };
      if (honeypot.value) body.hp = honeypot.value;

      fetch(base + "/submissions", {
        method: "POST",
        headers: { "Content-Type": "application/json", "Idempotency-Key": idempotencyKey },
        body: JSON.stringify(body),
      })
        .then(function (res) {
          return res.json().catch(function () { return null; }).then(function (payload) {
            if (res.ok) {
              var message = (config.display_options && config.display_options.success_message) || "Thanks!";
              card.replaceChild(el("p", { "class": "success", text: message }), form);
              return;
            }
            button.disabled = false;
            var error = (payload && payload.error) || {};
            if (res.status === 400 && error.details && error.details.fields) {
              Object.keys(error.details.fields).forEach(function (name) {
                if (!errors[name]) return;
                errors[name].textContent = FIELD_MESSAGES[error.details.fields[name]] || "Please check this field.";
                inputs[name].setAttribute("aria-invalid", "true");
              });
              status.textContent = "Please fix the highlighted fields.";
            } else if (res.status === 429) {
              status.textContent = "Too many attempts. Please try again in a minute.";
            } else if (res.status === 403) {
              status.textContent = "This form isn't available on this website.";
            } else if (res.status === 413) {
              status.textContent = "That's too much text. Please shorten your answers.";
            } else {
              status.textContent = "Something went wrong. Please try again.";
            }
          });
        })
        .catch(function () {
          button.disabled = false;
          status.textContent = "Couldn't reach the server. Please check your connection and try again.";
        });
    });
  }

  // Command queue: mount everything queued before the bundle arrived, then
  // replace the queue so later loaders on the page mount immediately.
  var pending = window.__leadCaptureQueue || [];
  window.__leadCaptureQueue = { push: mount };
  pending.forEach(mount);
})();
