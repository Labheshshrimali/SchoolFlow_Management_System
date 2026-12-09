# Optional OCR and Human Review

SchoolFlow supports OCR as an optional document feature. The normal event workflow does not depend on OCR.

## Supported document behavior

- `.txt`: reads plain text.
- Searchable `.pdf`: extracts selectable text with `pypdf`.
- `.png`, `.jpg`, `.jpeg`: recognizes image text with `pytesseract` and Tesseract.
- Image-based scanned `.pdf`: when a page has no selectable text, SchoolFlow extracts embedded page images with `pypdf` and runs Tesseract on them. Scanned-page OCR is limited to the first 10 PDF pages.
- Every uploaded document is marked `Pending review`. Authorized staff can correct the extracted text and save the review. The application stores the reviewer and review timestamp.

OCR accuracy depends on scan quality, language data, orientation and layout. The text is a draft, not an authoritative record. Compare it with the original document before marking it reviewed. Do not upload sensitive student records into the demo system.

## Windows setup

1. Install Tesseract OCR separately and include English language data (`eng.traineddata`). The Python package `pytesseract` is only a wrapper; it does not install the Tesseract program or its trained language models.
2. Confirm the English model is available. If Tesseract is installed at the standard path:

   ```powershell
   & "C:\Program Files\Tesseract-OCR\tesseract.exe" --list-langs
   ```

   The output should list `eng`.

3. If the executable or language data are in a non-standard location, set these variables in the same PowerShell window before running SchoolFlow:

   ```powershell
   $env:TESSERACT_CMD = "C:\Program Files\Tesseract-OCR\tesseract.exe"
   $env:TESSDATA_PREFIX = "C:\Program Files\Tesseract-OCR\tessdata"
   ```

4. Install the project Python dependencies if needed, then run `run.bat`. `requirements.txt` includes `pytesseract`, Pillow, and pypdf.
5. In the application, sign in as an authorized staff demo user, open **Documents**, select an event, and upload an image or scanned PDF.
6. Select the event in the document list, inspect and correct the extracted text against the source file, and choose **Save and mark reviewed**.

The file upload limit is 10 MB. Scanned-PDF OCR reads embedded raster images; it does not render vector-only pages. If the PDF is encrypted, damaged, has no embedded page images, or exceeds the supported OCR page limit, extraction may fail or be incomplete.

## Testing

The automated integration test creates a synthetic image and image-only PDF, uploads both through Flask, and checks text returned by the actual Tesseract engine:

```powershell
python -m unittest discover -s tests -v
```

`test_image_and_scanned_pdf_ocr_with_tesseract` is skipped if Tesseract or the `eng` traineddata is not installed. The human-review tests check pending status, saved corrections, reviewer metadata, and denial of student review access. OCR was tested on synthetic samples; this is not an accuracy study.
