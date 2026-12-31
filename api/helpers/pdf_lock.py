import threading

PDF_LOCK = threading.Lock()  # PDFium is not thread-safe
