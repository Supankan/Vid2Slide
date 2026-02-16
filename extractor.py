import sys
import json
import argparse
from pathlib import Path
import cv2
import numpy as np
from skimage.metrics import structural_similarity as ssim
import shutil
import img2pdf # Make sure to pip install img2pdf

# Force stdout to be unbuffered
sys.stdout.reconfigure(encoding='utf-8')

def log_to_electron(type_str, data):
    print(json.dumps({"type": type_str, "data": data}), flush=True)

class SlidePostProcessor:
    def __init__(self, output_dir: Path):
        self.output_dir = output_dir
        self.min_content_std = 12.0
        
    def run(self, raw_slides: list[Path]) -> list[Path]:
        log_to_electron("status", "Cleaning junk slides...")
        valid_slides = []
        for p in raw_slides:
            img = cv2.imread(str(p))
            if img is None: continue
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            if np.std(gray) > self.min_content_std:
                valid_slides.append(p)
            else:
                p.unlink(missing_ok=True)

        final_paths = []
        for idx, old_path in enumerate(sorted(valid_slides), 1):
            new_name = self.output_dir / f"slide_{idx:03d}.jpg"
            if old_path != new_name:
                shutil.move(str(old_path), str(new_name))
            final_paths.append(str(new_name))
        return final_paths

class AutoSlideExtractor:
    def __init__(self):
        self.capture_threshold = 0.93
        
    def extract(self, video_path, output_dir):
        cap = cv2.VideoCapture(str(video_path))
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        temp_dir = output_dir / "temp"
        temp_dir.mkdir(exist_ok=True)
        
        prev_gray = None
        frame_idx = 0
        last_saved = -999
        captured = []
        
        log_to_electron("status", "Scanning video...")
        
        while True:
            ret, frame = cap.read()
            if not ret: break
            
            if frame_idx % 10 == 0: 
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                gray_small = cv2.resize(gray, (100, 100))
                
                should_save = False
                if prev_gray is None:
                    should_save = True
                else:
                    score = ssim(prev_gray, gray_small, data_range=255)
                    if score < self.capture_threshold and (frame_idx - last_saved) > fps * 1.5:
                        should_save = True
                
                if should_save:
                    p = temp_dir / f"raw_{frame_idx}.jpg"
                    cv2.imwrite(str(p), frame)
                    captured.append(p)
                    prev_gray = gray_small
                    last_saved = frame_idx
                    log_to_electron("slide_found", str(p))
                
            if frame_idx % 50 == 0:
                progress = int((frame_idx / total) * 100)
                log_to_electron("progress", progress)
                
            frame_idx += 1
            
        cap.release()
        
        cleaner = SlidePostProcessor(output_dir)
        final_files = cleaner.run(captured)
        
        try: shutil.rmtree(temp_dir)
        except: pass
        
        log_to_electron("finished", final_files)

def create_pdf(source_dir, output_pdf):
    try:
        source_dir = Path(source_dir)
        # Find all jpgs in the directory
        images = sorted([str(p) for p in source_dir.glob("*.jpg")])
        
        if not images:
            log_to_electron("pdf_error", "No images found to convert.")
            return

        log_to_electron("status", "Generating PDF...")
        with open(output_pdf, "wb") as f:
            f.write(img2pdf.convert(images))
            
        log_to_electron("pdf_success", str(output_pdf))
        
    except Exception as e:
        log_to_electron("pdf_error", str(e))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest='command')

    # Command 1: Extract
    extract_p = subparsers.add_parser('extract')
    extract_p.add_argument("video_path")
    extract_p.add_argument("output_dir")

    # Command 2: PDF
    pdf_p = subparsers.add_parser('pdf')
    pdf_p.add_argument("source_dir")
    pdf_p.add_argument("output_pdf")

    args = parser.parse_args()
    
    if args.command == 'extract':
        extractor = AutoSlideExtractor()
        extractor.extract(args.video_path, args.output_dir)
    elif args.command == 'pdf':
        create_pdf(args.source_dir, args.output_pdf)