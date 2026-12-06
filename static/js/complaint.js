document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("complaintForm");
    const description = document.getElementById("description");
    const characterCount = document.getElementById("characterCount");
    const attachment = document.getElementById("attachment");
    const fileName = document.getElementById("fileName");
    const uploadBox = document.getElementById("uploadBox");

    if (!form || !description || !attachment || !uploadBox) return;

    const allowedExtensions = ["pdf", "jpg", "jpeg", "png", "doc", "docx"];
    const maxFileSize = 5 * 1024 * 1024;

    description.addEventListener("input", () => {
        characterCount.textContent = `${description.value.length} / 1000`;
    });

    function validateFile(file) {
        const extension = file.name.split(".").pop().toLowerCase();
        if (!allowedExtensions.includes(extension)) {
            alert("Please upload a PDF, JPG, PNG, DOC or DOCX file.");
            return false;
        }
        if (file.size > maxFileSize) {
            alert("File size must not exceed 5 MB.");
            return false;
        }
        fileName.textContent = `Selected file: ${file.name}`;
        return true;
    }

    attachment.addEventListener("change", () => {
        const file = attachment.files[0];
        if (file && !validateFile(file)) {
            attachment.value = "";
            fileName.textContent = "";
        }
    });

    uploadBox.addEventListener("dragover", event => {
        event.preventDefault();
        uploadBox.classList.add("dragover");
    });

    uploadBox.addEventListener("dragleave", () => {
        uploadBox.classList.remove("dragover");
    });

    uploadBox.addEventListener("drop", event => {
        event.preventDefault();
        uploadBox.classList.remove("dragover");
        const file = event.dataTransfer.files[0];
        if (!file) return;
        if (validateFile(file)) {
            const transfer = new DataTransfer();
            transfer.items.add(file);
            attachment.files = transfer.files;
        }
    });

    form.addEventListener("reset", () => {
        setTimeout(() => {
            characterCount.textContent = "0 / 1000";
            fileName.textContent = "";
            uploadBox.classList.remove("dragover");
        }, 0);
    });

    form.addEventListener("submit", event => {
        const title = document.getElementById("title").value.trim();
        const category = document.getElementById("category").value;
        const priority = document.getElementById("priority").value;
        const text = description.value.trim();
        const file = attachment.files[0];

        if (!title || !category || !priority) {
            event.preventDefault();
            alert("Please complete all required fields.");
            return;
        }
        if (text.length < 20 || text.length > 1000) {
            event.preventDefault();
            alert("Description must contain 20 to 1000 characters.");
            return;
        }
        if (file && !validateFile(file)) {
            event.preventDefault();
        }
    });
});
