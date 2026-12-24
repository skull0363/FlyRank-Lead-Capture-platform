// Loads the REAL embed snippet for the widget named in ?key=..., in preview mode.
(function () {
  var key = new URLSearchParams(location.search).get("key");
  if (!key || !/^wk_[A-Za-z0-9_-]{10,64}$/.test(key)) return;
  var script = document.createElement("script");
  script.async = true;
  script.src = "/v1/loader.js";
  script.setAttribute("data-widget-key", key);
  script.setAttribute("data-preview", "");
  document.getElementById("slot").appendChild(script);
})();
