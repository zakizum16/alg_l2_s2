import tkinter as tk
from tkinter import filedialog
from pathlib import Path
from PIL import Image, ImageTk
from compressor import JPEGLikeCompressor

class JlikeViewer:
    def __init__(self, root):
        self.root = root
        self.root.title("JLIKE просмотрщик")
        tk.Button(root, text="Открыть .jlike", command=self.open_file).pack(pady=10)
        self.label = tk.Label(root)
        self.label.pack()
    
    def open_file(self):
        path = filedialog.askopenfilename(filetypes=[("JLIKE files", "*.jlike")])
        if path:
            with open(path, 'rb') as f:
                data = f.read()
            img = JPEGLikeCompressor().decompress(data)
            pil_img = Image.fromarray(img.data) if img.data.ndim==2 else Image.fromarray(img.data, 'RGB')
            self.img_tk = ImageTk.PhotoImage(pil_img)
            self.label.config(image=self.img_tk)
            self.root.geometry(f"{pil_img.width+20}x{pil_img.height+20}")

if __name__ == "__main__":
    root = tk.Tk()
    JlikeViewer(root)
    root.mainloop()