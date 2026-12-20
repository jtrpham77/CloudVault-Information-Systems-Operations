const statusEl = document.getElementById("status");

function setStatus(text) {
  statusEl.textContent = text;
}

function readAsBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result.split(",")[1]);
    reader.onerror = () => reject(new Error("Could not read the file."));
    reader.readAsDataURL(file);
  });
}

async function uploadFile() {
  const owner = document.getElementById("owner").value.trim();
  const file = document.getElementById("file").files[0];
  if (!owner || !file) {
    setStatus("Enter your name and choose a file.");
    return;
  }
  if (file.size > 3 * 1024 * 1024) {
    setStatus("The file is larger than 3 MB.");
    return;
  }
  setStatus("Uploading...");
  try {
    const data = await readAsBase64(file);
    const res = await fetch(API_URL + "/upload", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        owner: owner,
        filename: file.name,
        content_type: file.type || "application/octet-stream",
        data: data
      })
    });
    const out = await res.json();
    if (res.ok) {
      setStatus("Registered: " + out.file_key);
      loadFiles();
    } else {
      setStatus("Upload failed: " + out.error);
    }
  } catch (err) {
    setStatus("Error: " + err.message);
  }
}

async function loadFiles() {
  const rows = document.getElementById("rows");
  try {
    const res = await fetch(API_URL + "/files");
    const items = await res.json();
    rows.innerHTML = "";
    items.forEach((f) => {
      const tr = document.createElement("tr");
      const cells = [f.filename, f.owner, f.size_bytes, f.uploaded_at];
      cells.forEach((c) => {
        const td = document.createElement("td");
        td.textContent = c;
        tr.appendChild(td);
      });
      const td = document.createElement("td");
      const a = document.createElement("a");
      a.href = f.download_url;
      a.textContent = "Download";
      a.target = "_blank";
      td.appendChild(a);
      tr.appendChild(td);
      rows.appendChild(tr);
    });
  } catch (err) {
    setStatus("Could not load files: " + err.message);
  }
}

document.getElementById("upload").addEventListener("click", uploadFile);
document.getElementById("refresh").addEventListener("click", loadFiles);
loadFiles();
