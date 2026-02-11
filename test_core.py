import pytest
import fitz
import os
from pdf_processor import PDFProcessor
from PIL import Image

def create_test_pdf(path, rotate=0):
    """创建一个包含图片的 PDF，通过 get_image_info 的矩阵来验证"""
    doc = fitz.open()
    page = doc.new_page()
    
    # 100x100 红色块
    pix = fitz.Pixmap(fitz.csRGB, (0, 0, 100, 100))
    pix.clear_with(255)
    
    # 在 PDF 中，insert_image 的 rotate 参数会影响内容流中的矩阵
    img_rect = fitz.Rect(50, 50, 150, 150)
    page.insert_image(img_rect, pixmap=pix, rotate=rotate)
    
    doc.save(path)
    doc.close()

def test_rotation_detection():
    """测试矩阵旋转检测是否准确"""
    test_pdf = "test_rot.pdf"
    processor = PDFProcessor()
    
    # 模拟不同的矩阵输入直接测试 _get_rotation_from_matrix
    # 0度: [1, 0, 0, 1, 0, 0]
    assert processor._get_rotation_from_matrix([1, 0, 0, 1, 0, 0]) == 0
    # 90度 (顺时针): [0, 1, -1, 0, x, y] -> b > a (1 > 0) -> 270 (CCW) = 90 (CW)
    # 根据代码逻辑: if b > 0: return 270. 
    # 在 PDF 中 90度顺时针矩阵通常是 [0, 1, -1, 0, ...]
    assert processor._get_rotation_from_matrix([0, 1, -1, 0, 0, 0]) == 270 # CCW 270 = CW 90
    # 180度: [-1, 0, 0, -1, x, y]
    assert processor._get_rotation_from_matrix([-1, 0, 0, -1, 0, 0]) == 180
    # 270度 (顺时针) = 90度 (逆时针): [0, -1, 1, 0, x, y]
    assert processor._get_rotation_from_matrix([0, -1, 1, 0, 0, 0]) == 90 # CCW 90 = CW 270

    processor.close()
    if os.path.exists(test_pdf):
        os.remove(test_pdf)

def test_safe_naming_conflict():
    """测试罗马数字冲突处理"""
    processor = PDFProcessor()
    pdf_path = "Test.pdf"
    output_dir = "output"
    if not os.path.exists(output_dir): os.makedirs(output_dir)
    
    base_name = "Test_P1_ID123.png"
    full_path = os.path.join(output_dir, base_name)
    
    # 创建第一个文件
    with open(full_path, "w") as f: f.write("test")
    
    try:
        # 第一次冲突，应为 ii
        name2 = processor._generate_safe_filename(pdf_path, 1, 123, "png")
        assert name2 == "Test_P1_ID123_ii.png"
        
        # 创建第二个文件
        with open(os.path.join(output_dir, name2), "w") as f: f.write("test")
        
        # 第二次冲突，应为 iii
        name3 = processor._generate_safe_filename(pdf_path, 1, 123, "png")
        assert name3 == "Test_P1_ID123_iii.png"
        
    finally:
        # 清理
        if os.path.exists(full_path): os.remove(full_path)
        if os.path.exists(os.path.join(output_dir, "Test_P1_ID123_ii.png")): 
            os.remove(os.path.join(output_dir, "Test_P1_ID123_ii.png"))

def test_extraction_with_rotation():
    """测试带旋转的物理导出"""
    test_pdf = "test_ext_rot.pdf"
    output_dir = "output"
    if not os.path.exists(output_dir): os.makedirs(output_dir)
    
    create_test_pdf(test_pdf)
    processor = PDFProcessor()
    images = processor.load_pdf(test_pdf)
    xref = images[0]["xref"]
    
    # 导出并物理旋转 90 度
    save_path = processor.extract_image(xref, output_dir, rotation=90)
    assert os.path.exists(save_path)
    
    # 验证导出的图片尺寸（由于是正方形，旋转后还是 100x100，但我们可以验证它能被打开）
    with Image.open(save_path) as img:
        assert img.size == (100, 100)
    
    processor.close()
    if os.path.exists(test_pdf): os.remove(test_pdf)
    if os.path.exists(save_path): os.remove(save_path)

def test_replacement_with_rotation():
    """测试带旋转的图片替换"""
    test_pdf = "test_rep_rot.pdf"
    output_pdf = "output/test_rep_rot_mod.pdf"
    new_img_path = "test_new_img.png"
    
    # 创建新图片
    new_img = Image.new('RGB', (100, 100), color = 'blue')
    new_img.save(new_img_path)
    
    try:
        create_test_pdf(test_pdf)
        processor = PDFProcessor()
        images = processor.load_pdf(test_pdf)
        xref = images[0]["xref"]
        
        # 替换并旋转 180 度
        success = processor.replace_image_atomic(xref, new_img_path, output_pdf, rotation=180)
        assert success is True
        assert os.path.exists(output_pdf)
        
        # 显式关闭 processor 以释放文件句柄
        processor.close()
        
        # 验证新 PDF
        new_doc = fitz.open(output_pdf)
        new_images = new_doc.get_page_images(0)
        assert len(new_images) > 0
        new_doc.close()
        
    finally:
        if 'processor' in locals(): processor.close()
        if os.path.exists(test_pdf): 
            try: os.remove(test_pdf)
            except: pass
        if os.path.exists(new_img_path): os.remove(new_img_path)
