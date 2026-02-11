import fitz  # PyMuPDF
import os
from PIL import Image
import io
import hashlib
import time

class PDFProcessor:
    def __init__(self, output_dir="output"):
        self.doc = None
        self.file_path = None
        self.images_info = []  # 存储图片元数据
        self.output_dir = output_dir
        
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

    def load_pdf(self, path):
        """加载 PDF 并扫描图片，包含矩阵旋转信息"""
        if not os.path.exists(path):
            raise FileNotFoundError(f"文件未找到: {path}")
        
        self.doc = fitz.open(path)
        self.file_path = path
        self.images_info = []
        
        # 建立 xref 到 matrix 的映射，因为 get_image_info 包含矩阵
        for page_index in range(len(self.doc)):
            page = self.doc[page_index]
            # get_image_info 会返回页面上所有图片实例的元数据
            img_list = page.get_image_info(xrefs=True)
            
            for info in img_list:
                xref = info["xref"]
                # 即使同一个 xref 在多处出现，我们也可以分别记录，或者取第一个
                # 这里为了简化，每个实例都记录，因为不同实例可能有不同矩阵
                base_image = self.doc.extract_image(xref)
                if not base_image: continue

                # 安全获取矩阵，有些情况下可能不存在
                matrix = info.get("matrix", [1, 0, 0, 1, 0, 0])
                rotation = self._get_rotation_from_matrix(matrix)
                
                self.images_info.append({
                    "xref": xref,
                    "page": page_index + 1,
                    "width": base_image["width"],
                    "height": base_image["height"],
                    "ext": base_image["ext"],
                    "colorspace": base_image["colorspace"],
                    "matrix": matrix,
                    "suggested_rotation": rotation,
                    "smask": info.get("smask", 0),
                })
        return self.images_info

    def _get_rotation_from_matrix(self, matrix):
        """从变换矩阵推算旋转角度"""
        a, b, c, d, e, f = matrix
        # 简化逻辑：PDF 旋转通常是 90 度的倍数
        if abs(b) > abs(a):
            if b > 0: return 270
            else: return 90
        else:
            if a < 0: return 180
            else: return 0

    def _generate_safe_filename(self, pdf_path, page, xref, ext, user_name=None):
        """生成安全的、不重复的文件名，支持罗马数字冲突处理"""
        base_pdf_name = os.path.splitext(os.path.basename(pdf_path))[0]
        
        if user_name:
            filename = f"{user_name}.{ext}"
        else:
            filename = f"{base_pdf_name}_P{page}_ID{xref}.{ext}"
        
        # 冲突检查与处理
        if not os.path.exists(self.output_dir): os.makedirs(self.output_dir)
        
        full_path = os.path.join(self.output_dir, filename)
        if not os.path.exists(full_path):
            return filename
            
        # 罗马数字映射 (扩充至 20 以显专业)
        romans = ["ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", 
                  "xi", "xii", "xiii", "xiv", "xv", "xvi", "xvii", "xviii", "xix", "xx"]
        name_part = os.path.splitext(filename)[0]
        
        for suffix in romans:
            new_filename = f"{name_part}_{suffix}.{ext}"
            if not os.path.exists(os.path.join(self.output_dir, new_filename)):
                return new_filename
                
        # 兜底：如果罗马数字也用完了（不太可能），用时间戳
        return f"{name_part}_{int(time.time())}.{ext}"

    def extract_image(self, xref, output_dir=None, rotation=0, custom_name=None):
        """
        提取图片。
        rotation: 额外旋转角度 (0, 90, 180, 270)
        """
        if not self.doc:
            return None
        
        target_dir = output_dir if output_dir else self.output_dir
        
        # 查找图片元数据
        img_meta = next((img for img in self.images_info if img["xref"] == xref), None)
        if not img_meta:
            return None

        base_image = self.doc.extract_image(xref)
        image_bytes = base_image["image"]
        ext = base_image["ext"]
        
        # 处理重名
        filename = self._generate_safe_filename(self.file_path, img_meta["page"], xref, ext, custom_name)
        save_path = os.path.join(target_dir, filename)
        
        # 如果有旋转需求，使用 Pillow 处理
        if rotation % 360 != 0:
            img = Image.open(io.BytesIO(image_bytes))
            # 注意：Pillow 的 rotate 是逆时针，PDF 习惯是顺时针，这里做转换
            # 且我们使用 transpose 保证 90 度旋转的无损性（相对于 rotate 的重采样）
            rot_map = {90: Image.ROTATE_270, 180: Image.ROTATE_180, 270: Image.ROTATE_90}
            img = img.transpose(rot_map.get(rotation % 360))
            img.save(save_path, quality=100, subsampling=0) # 尽量保持高质量
        else:
            with open(save_path, "wb") as f:
                f.write(image_bytes)
            
        return save_path

    def replace_image_2a(self, xref, new_image_path, output_path, rotation=0):
        """
        完美替换图片。支持替换前的预旋转。
        """
        if not self.doc:
            return False

        target_image_path = new_image_path
        
        # 如果需要旋转后再替换
        if rotation % 360 != 0:
            img = Image.open(new_image_path)
            rot_map = {90: Image.ROTATE_270, 180: Image.ROTATE_180, 270: Image.ROTATE_90}
            img = img.transpose(rot_map.get(rotation % 360))
            # 使用 xref 确保临时文件名唯一
            temp_path = f"temp_rot_xref{xref}.png"
            img.save(temp_path)
            target_image_path = temp_path

        # 遍历页面找到引用该 xref 的地方
        for page in self.doc:
            page.replace_image(xref, filename=target_image_path)
            
        self.doc.save(output_path)
        
        # 清理临时文件
        if target_image_path.startswith("temp_rot_xref") and os.path.exists(target_image_path):
            os.remove(target_image_path)
            
        return True

    def close(self):
        if self.doc and not self.doc.is_closed:
            self.doc.close()
        self.doc = None
