// Conta as palavras do texto principal e mostra "≈ N min de leitura" por 5 segundos.
const area = document.querySelector("article, main, [role=main]") || document.body;
if (!area || document.querySelector("[contenteditable=true], textarea")) return;
let words = 0;
area.querySelectorAll("p").forEach(p => { words += p.innerText.trim().split(/\s+/).filter(Boolean).length; });
if (words < 400) return;
const minutes = Math.max(1, Math.round(words / 230));
const pill = document.createElement("div");
pill.textContent = `≈ ${minutes} min de leitura`;
Object.assign(pill.style, {
  position: "fixed", left: "16px", bottom: "16px", zIndex: 2147483647, padding: "6px 12px",
  background: "#1A1A18", color: "#F1EDE4", font: "13px system-ui, sans-serif", borderRadius: "999px",
  opacity: "0", transition: "opacity .4s", pointerEvents: "none",
});
document.documentElement.appendChild(pill);
requestAnimationFrame(() => { pill.style.opacity = "0.92"; });
setTimeout(() => { pill.style.opacity = "0"; setTimeout(() => pill.remove(), 500); }, 5000);
