<img width="1401" height="949" alt="Screenshot 2026-12-07 204528" src="https://github.com/user-attachments/assets/c1a1158c-8e36-4909-b3cf-9703be9f10e9" />
<img width="1165" height="931" alt="2" src="https://github.com/user-attachments/assets/5f7d43e7-6b0c-4fba-aac4-68d11883169d" />
<img width="1116" height="841" alt="3" src="https://github.com/user-attachments/assets/434ac5b1-3bbd-4632-b352-b398b9bc71e7" />


Use Online (No Install — Mobile & PC) - 
[https://ninadmhaskar1988.github.io/GovDoc-Studio-Pro]

## How to Use

### Option 1: Use Online (No Install — Mobile & PC)
👉 **[Open GovDoc Studio Pro Web App](https://ninadmhaskar1988.github.io/GovDoc-Studio-Pro/)**

---

### Option 2: Windows PC App — Run from Source (Python)
 👉 **[Open `desktop_app` Folder](./desktop_app)**

#### Prerequisites
- **Windows 10 / 11**
- **Python 3.10 or higher** installed with **"Add Python to PATH"** checked

#### How to Run `GovDoc Studio.py`

1. **Download or clone this repository** and open the `desktop_app` folder:
   ```bash
   cd desktop_app

2. Install the required Python packages:

   pip install -r requirements.txt

3.  Run the application:

   python "GovDoc_Studio_Pro.py"



# GovDoc Studio Pro

A **100% Free, Private, Client-Side Document & Photo Utility** built for Indian government exam aspirants (MPSC, UPSC, SSC, IBPS, SBI, RRB, MH Police) and everyday document formatting.

**Zero Uploads • Zero Server Cost • Works in English, हिंदी & मराठी**

---

## Key Features

### 1. Photo & Signature Editor
- **Official Exam Presets:** One-click dimensions, DPI, and KB limits for MPSC, UPSC, SSC, IBPS/SBI, RRB, MH Police, and Indian Passport (35×45 mm).
- **AI Background Remover:** Runs directly in the browser with custom background colors (White, Light Blue, Passport Blue, Gray, or Custom).
- **Interactive Crop & Rotate:** Drag to crop with mouse/touch, rotate 90°, and add Name & Date strip below the photo.
- **Exact KB & DPI Control:** Compresses or pads small photos/signatures to match strict portal Min–Max KB requirements and writes exact DPI metadata.
- **Signature Clean & Document Scan:** Instant black-and-white signature cleanup and document contrast enhancement.
- **Portal Validator:** Live checklist for file size (KB), resolution, DPI, and filename rules.

### 2. Print Sheet & ID Card Maker
- **Passport Print Sheet:** Presets for Indian Passport (35×45 mm), Stamp (20×25 mm), PAN (25×35 mm), US/Visa (51×51 mm), plus manual size and custom paper (4×6, A4, Custom mm).
- **ID Card Print Maker:** Combine Front & Back ID images Side-by-Side or Top-and-Bottom with manual gap (mm) and cutting borders. Export as 300 DPI JPG or Print-Ready PDF.

### 3. PDF Studio
- **PDF Merger & Compressor:** Combine multiple images and PDFs into a single PDF with custom image quality and reordering.
- **PDF to JPG Converter:** Convert all or specific page ranges to target KB JPGs (auto-ZIP for multiple pages).
- **PDF Page Extractor:** Extract specific pages (e.g., `1-2, 4`) into a new PDF.

### 4. Student Utilities & One-Click Documents Kit
- **Strict JPG Converter & EXIF Cleaner:** Strips GPS/camera metadata and outputs clean standard JPGs.
- **Exact Age Calculator:** `DD/MM/YYYY` format for exam cut-off date calculations.
- **CGPA to Percentage Converter:** Quick conversion with custom multipliers (`9.5`, `10.0`, `8.9`).
- **One-Click Documents Kit:** Preview all generated documents and extra files with checkboxes, then export everything in a single ZIP.

---

## Privacy First
All image, PDF, ZIP, and AI processing happens **100% locally inside your browser**. Your photos and documents are never uploaded to any server.

## Tech Stack
- Pure HTML5, CSS3, Vanilla JavaScript (HTML5 Canvas)
- `pdf-lib` & `PDF.js` (Client-side PDF processing)
- `JSZip` (Client-side ZIP generation)
- `@imgly/background-removal` (In-browser AI background removal)
