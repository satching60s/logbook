document.addEventListener("DOMContentLoaded", () => {
  const forms = document.querySelectorAll("form[data-confirm]");
  forms.forEach((form) => {
    form.addEventListener("submit", (event) => {
      const message = form.getAttribute("data-confirm") || "実行しますか？";
      if (!window.confirm(message)) {
        event.preventDefault();
      }
    });
  });
});
