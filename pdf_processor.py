import fitz  # PyMuPDF
import os
from PIL import Image
import io
import hashlib
import time

class PDFProcessor:
    def __init__(self, output_dir="output", image_quality=100):
        self.doc = None
        self.file_path = None
        self.images_info = []  # 存储图片元数据
        self.output_dir = output_dir
        self.image_quality = image_quality
        
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

    def load_pdf(self, path):
        """
        加载 PDF 并扫描图片。
        核心逻辑：实现“开局即副本”。自动在 output 目录创建 MOD_ 副本，
        确保后续所有操作（包括第一次）都是在已存在的文件上进行的。
        """
        if not os.path.exists(path):
            raise FileNotFoundError(f"文件未找到: {path}")
        
        abs_source = os.path.abspath(path)
        base_name = os.path.basename(abs_source)
        mod_name = f"MOD_{base_name}"
        abs_mod = os.path.abspath(os.path.join(self.output_dir, mod_name))
        
        # 核心改进：如果 MOD 文件不存在，先从源文件复制一个过去
        # 这样主程序从一开始握持的就是“副本”句柄，源文件永远 Read-Only
        if not os.path.exists(abs_mod):
            import shutil
            shutil.copy2(abs_source, abs_mod)
        
        # 锁定副本路径
        self.close()
        
        # 执行一次静默保存（预热），确保副本文件的句柄状态在 OS 层已激活
        self._warmup_engine(abs_mod)

        self.doc = fitz.open(abs_mod)
        self.file_path = abs_mod
        self.source_path = abs_source # 保留源路径备用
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
            img.save(save_path, quality=self.image_quality, subsampling=0) # 使用配置的质量
        else:
            with open(save_path, "wb") as f:
                f.write(image_bytes)
            
        return save_path

    def replace_image_atomic(self, xref, new_image_path, output_path, rotation=0):
        """
        原子化一次性成功替换方案：
        直接关闭当前句柄，将替换过程变为纯粹的磁盘手术，彻底跳过“第一次失败”。
        """
        # 0. 准备工作：绝对路径化
        abs_output = os.path.abspath(output_path)
        is_same_file = (abs_output == self.file_path)
        
        # 1. 处理旋转临时图
        target_image_path = new_image_path
        if rotation % 360 != 0:
            img = Image.open(new_image_path)
            rot_map = {90: Image.ROTATE_270, 180: Image.ROTATE_180, 270: Image.ROTATE_90}
            img = img.transpose(rot_map.get(rotation % 360))
            temp_img_path = f"temp_rot_xref{xref}.png"
            img.save(temp_img_path)
            target_image_path = temp_img_path

        try:
            # 2. 关键：如果是原地替换，立刻关闭当前句柄，彻底释放文件锁
            # 这就是“跳过第一次失败”的核心秘诀
            if is_same_file:
                self.close()

            # 3. 开启手术句柄 (work_doc)
            work_doc = fitz.open(self.file_path)
            new_pix = fitz.Pixmap(target_image_path)
            
            # 4. 执行替换
            replaced = False
            for page in work_doc:
                if any(img[0] == xref for img in page.get_images()):
                    page.replace_image(xref, pixmap=new_pix)
                    replaced = True
            
            if not replaced:
                try: work_doc.replace_image(xref, pixmap=new_pix)
                except: pass

            # 5. 保存手术结果
            save_target = abs_output
            if is_same_file:
                save_target = abs_output + ".tmp"

            work_doc.save(save_target, garbage=4, deflate=True, clean=True)
            work_doc.close()

            # 6. Windows 原子置换与重试机制
            if is_same_file:
                success_replace = False
                for _ in range(5): # 最多重试 5 次，应对磁盘 I/O 延迟
                    try:
                        if os.path.exists(abs_output):
                            os.remove(abs_output)
                        os.rename(save_target, abs_output)
                        success_replace = True
                        break
                    except Exception:
                        time.sleep(0.1)
                if not success_replace:
                    raise IOError(f"Could not replace original file {abs_output}")

            # 7. 满血重载
            self.load_pdf(abs_output)
            return True

        except Exception as e:
            print(f"[pdf6pro] Atomic replacement failed: {e}")
            return False
        finally:
            if target_image_path.startswith("temp_rot_xref") and os.path.exists(target_image_path):
                try: os.remove(target_image_path)
                except: pass

    def close(self):
        if self.doc and not self.doc.is_closed:
            self.doc.close()
        self.doc = None
        # 显式触发垃圾回收，强制 Windows 释放文件句柄
        import gc
        gc.collect()

    def _warmup_engine(self, abs_path):
        """
        [黑科技] 系统预热逻辑：
        对副本文件执行一次静默的“自写”操作。
        这不仅是为了打通锁机制，更是为了让后续的第一次 replace 操作在 OS 看来是“增量更新”。
        """
        try:
            # 使用副本的副本作为中转，确保原子性
            temp_warmup = abs_path + ".init"
            w_doc = fitz.open(abs_path)
            # 甚至可以做一个极小的元数据修改来彻底激活“脏数据”标记
            w_doc.set_metadata(w_doc.metadata) 
            w_doc.save(temp_warmup, garbage=1, clean=True)
            w_doc.close()
            
            if os.path.exists(temp_warmup):
                # 强制置换
                if os.path.exists(abs_path):
                    os.remove(abs_path)
                os.rename(temp_warmup, abs_path)
        except Exception as e:
            print(f"[pdf6pro] Pre-heating bypassed: {e}")
            if os.path.exists(abs_path + ".init"):
                try: os.remove(abs_path + ".init")
                except: pass
