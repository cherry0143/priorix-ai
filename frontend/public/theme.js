// Applies the saved theme before first paint so the page never flashes the wrong one.
(function () {
  var theme = "system";
  try {
    theme = JSON.parse(localStorage.getItem("priorix-preferences") || "{}").state.theme || "system";
  } catch (e) { /* no saved preference */ }
  var dark = theme === "dark" || (theme === "system" && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.classList.toggle("dark", dark);
})();
