# GovDoc Studio Pro 📄✨

![Visitors](https://api.visitorbadge.io/api/visitors?path=https%3A%2F%2Fgithub.com%2Fninadmhaskar1988%2FGovDoc-Studio-Pro&label=Visitors&countColor=%23141414&labelColor=%23FFD23F)
![PC EXE Downloads](https://img.shields.io/github/downloads/ninadmhaskar1988/GovDoc-Studio-Pro/total?color=7CE0C3&label=PC%20EXE%20Downloads&labelColor=141414)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Web%20%28Mobile%20%26%20PC%29-C9B6FF?labelColor=141414)
![Privacy](https://img.shields.io/badge/Privacy-100%25%20Offline%20%26%20Local-7CE0C3?labelColor=141414)

**GovDoc Studio Pro** is a 100% private, offline-first toolkit designed for Indian government exam aspirants (**MPSC, UPSC, SSC, IBPS/SBI, RRB, Maharashtra Police, Indian Passport**) and everyday document preparation. Your photos and PDFs never leave your device.

---

## 🌐 Quick Links

* **📱 Use Online (Android Mobile & PC Browser — No Install Needed):**  
  👉 **[Open GovDoc Studio Pro Web App](https://ninadmhaskar1988.github.io/GovDoc-Studio-Pro/)**
* **💻 Download for Windows PC (Portable `.exe` with Offline AI Background Remover):**  
  👉 **[Download Latest Windows EXE](https://github.com/ninadmhaskar1988/GovDoc-Studio-Pro/releases/latest)**

---

## ✨ Key Features

### 1. Photo & Signature Editor
* **Exam Presets:** Built-in exact dimensions, DPI, and KB limits for **MPSC, UPSC, SSC, IBPS/SBI, RRB, MH Police, and Indian Passport (35×45 mm)**, plus a **Manual / Original** mode.
* **Exact KB Compression & Smart Padding:** Compresses photos to your target KB and safely pads tiny files (like signatures) to meet strict portal minimum-KB requirements.
* **Interactive Crop & Rotate:** Touch-friendly (Mobile) and Mouse-friendly (PC) cropping with 90° rotation.
* **AI Background Removal *(Windows Desktop App)*:** One-click offline background removal (`u2net.onnx`) with White, Light Blue, Passport Blue, Gray, or Custom background colors.
* **Name & Date Strip:** Automatically adds a clean candidate Name & Date strip below the photo.
* **Signature Clean & Document Scan Filters:** Removes grey shadows from signatures and enhances scanned documents.
* **Portal Validator:** Live checklist verifying file size (KB), resolution (px/DPI), and clean filename rules.

### 2. Print Sheet & ID Card Maker
* **Passport Print Sheet:** Arrange multiple passport/stamp/PAN/Visa photos on **4×6 inch**, **A4**, or **Custom (mm)** sheets with optional cutting borders. Export as high-DPI **JPG** or **PDF**.
* **ID Card Print Maker:** Place Front & Back of Aadhaar, PAN, or Voter ID side-by-side or stacked on A4 / 4×6 paper at 300 DPI.

### 3. PDF Studio
* **PDF Merger & Compressor:** Combine multiple Images and PDFs, reorder pages, and compress to a target KB size.
* **PDF to JPG Converter:** Convert specific pages or all pages to JPG (auto-zipped for multiple pages).
* **PDF Page Extractor:** Extract specific page ranges (e.g., `1-2, 4`) into a new PDF.
* **PDF Password Remover *(Windows Desktop App)*:** Unlock password-protected PDFs locally.

### 4. Student Utilities & One-Click Documents Kit
* **Strict JPG Converter & EXIF Cleaner:** Strips GPS/camera metadata and outputs clean standard JPEGs.
* **Exact Age Calculator:** Calculate exact age in Years, Months, and Days against any exam cut-off date (`DD/MM/YYYY`).
* **CGPA to Percentage Calculator:** Supports custom multipliers (`9.5`, `10.0`, `8.9`, etc.).
* **One-Click Documents Kit:** Preview, select, and bundle your processed photo, sheets, PDFs, and extra documents into a single `.zip` file.
* **Multilingual UI:** Switch anytime between **मराठी (Marathi)**, **हिंदी (Hindi)**, and **English**.

---

## 🚀 How to Use (Step-by-Step)

### Option 1: Online Web App (Android Mobile & PC Browser)
1. Open **[https://ninadmhaskar1988.github.io/GovDoc-Studio-Pro/](https://ninadmhaskar1988.github.io/GovDoc-Studio-Pro/)** in Chrome, Edge, or any modern browser.
2. Select your language (**मराठी / हिंदी / English**) at the top.
3. Choose a tab, select your photo/PDF, and download the processed file directly to your device.
4. *100% Client-Side:* All processing happens inside your browser—nothing is uploaded to any server.

---

### Option 2: Portable Windows Desktop App (`.exe` — No Python Needed)
Best for Windows 10 / 11 (64-bit) users who also want **Offline AI Background Removal** and **PDF Password Removal**.

1. Go to the **[Releases Page](https://github.com/ninadmhaskar1988/GovDoc-Studio-Pro/releases/latest)** and download **`GovDoc Studio Pro.exe`**.
2. Place the `.exe` in any folder (e.g., `Desktop` or `D:\GovDoc`). No installation is required.
3. Double-click to run.
   * *Note on Windows SmartScreen:* Because this is a free, unsigned open-source `.exe`, Windows may show a blue *"Windows protected your PC"* popup on the first run. Click **More info** → **Run anyway**.
4. **First-Time AI Model Setup:** On first launch with internet enabled, the app downloads the lightweight AI model (`u2net.onnx`, ~176 MB) once into a local `rembg_models` folder. After that, AI background removal works **100% offline**.

---

### Option 3: Run from Python Source Code (For Developers)
If you want to run or modify the desktop app using Python (3.10+):

1. **Clone the repository:**
   ```bash
   git clone https://github.com/ninadmhaskar1988/GovDoc-Studio-Pro.git
   cd GovDoc-Studio-Pro/desktop_app
   ```
2. **Create a virtual environment & install dependencies:**
   ```bash
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. **Run the app:**
   ```bash
   python GovDoc_Studio_Pro.py
   ```

---

## 📁 Repository Structure

```text
GovDoc-Studio-Pro/
├── index.html                  # Mobile & PC optimized Web App (GitHub Pages)
├── README.md                   # Documentation & links
├── LICENSE                     # License file
└── desktop_app/
    ├── GovDoc_Studio_Pro.py    # Windows Desktop App (pywebview + Offline AI)
    └── requirements.txt        # Python dependencies
```

---

## 🔒 Privacy & Security
* **Zero Telemetry / Zero Uploads:** All image and PDF operations run locally on your device.
* **Metadata Stripping:** Output JPEGs automatically strip camera EXIF and GPS metadata.
* **No API Keys Required:** Completely free to use without accounts or subscriptions.

---

## 🙏 Credits & AI Models

GovDoc Studio Pro uses the following open-source AI models and libraries for offline/client-side background removal:

* **Desktop App (Windows EXE):**
  * **[rembg](https://github.com/danielgatis/rembg)** by Daniel Gatis — Python background removal tool.
  * **[U²-Net (`u2net.onnx`)](https://github.com/xuebinqin/U-2-Net)** by Xuebin Qin et al. — Deep learning model for salient object detection and background removal.
  * **[ONNX Runtime](https://github.com/microsoft/onnxruntime)** by Microsoft — High-performance local AI inference engine.

* **Web App (Browser / Mobile):**
  * **[@imgly/background-removal](https://github.com/imgly/background-removal-js)** by IMG.LY — Client-side, privacy-first AI background removal running directly in the browser.

* **Core Document & PDF Libraries:**
  * [PyWebView](https://github.com/r0x0r/pywebview), [Pillow](https://python-pillow.org/), [PyMuPDF](https://pymupdf.readthedocs.io/), [jsPDF](https://github.com/parallax/jsPDF), [pdf-lib](https://pdf-lib.js.org/), [PDF.js](https://mozilla.github.io/pdf.js/), and [JSZip](https://stuk.github.io/jszip/).

## 📜 License
This project is open-source and available under the terms of the included [LICENSE](LICENSE) file.
