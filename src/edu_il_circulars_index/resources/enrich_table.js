// AI DISCLOSURE: The draft for this script was curated and adapted manually by
// the author from generated outputs in a chat with https://duck.ai/.

const table = document.querySelector("#data-table");

// Type query to filter rows by.
const filter = document.querySelector("#filter");
const tbody = table.tBodies[0];
function applyFilter() {
  const words = filter.value.trim().toLowerCase().split(/\s+/).filter(Boolean);

  for (const row of tbody.rows) {
    const text = row.textContent.toLowerCase();
    row.hidden = !words.every(word => text.includes(word));
  }
}

filter.addEventListener("input", applyFilter);
window.addEventListener("pageshow", applyFilter);

// Click column headers to sort by.
const headers = table.querySelectorAll("thead th");
headers.forEach((header, columnIndex) => {
  header.style.setProperty("cursor", "pointer", "important");

  header.addEventListener("click", () => {
    const ascending = header.dataset.direction !== "ascending";

    headers.forEach(h => delete h.dataset.direction);
    header.dataset.direction = ascending ? "ascending" : "descending";

    const rows = [...tbody.rows];

    rows.sort((rowA, rowB) => {
      const a = rowA.cells[columnIndex].textContent.trim();
      const b = rowB.cells[columnIndex].textContent.trim();
      const numberA = Number(a);
      const numberB = Number(b);

      const comparison =
        a !== "" && b !== "" &&
        Number.isFinite(numberA) && Number.isFinite(numberB)
          ? numberA - numberB
          : a.localeCompare(b, undefined, {
              numeric: true,
              sensitivity: "base"
            });

      return ascending ? comparison : -comparison;
    });

    tbody.append(...rows);
  });
});
