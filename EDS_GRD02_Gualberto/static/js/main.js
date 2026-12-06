document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".flash").forEach((item) => {
    item.addEventListener("click", () => item.remove());
  });
});
