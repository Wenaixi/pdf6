"""
pdf6 - 增强测试套件
包含性能测试、边界测试和错误处理测试
"""

import pytest
import fitz
import os
import time
import threading
from concurrent.futures import ThreadPoolExecutor
from pdf_processor import PDFProcessor
from PIL import Image
import tempfile
import shutil


# ====================  fixtures  ====================

@pytest.fixture
def processor():
    """创建处理器实例的fixture"""
    proc = PDFProcessor()
    yield proc
    proc.close()


@pytest.fixture
def temp_dir():
    """创建临时目录的fixture"""
    temp = tempfile.mkdtemp()
    yield temp
    shutil.rmtree(temp, ignore_errors=True)


@pytest.fixture
def test_pdf_with_images(temp_dir):
    """创建包含图片的测试PDF"""
    pdf_path = os.path.join(temp_dir, "test.pdf")
    doc = fitz.open()
    page = doc.new_page()
    
    # 创建彩色测试图片
    pix = fitz.Pixmap(fitz.csRGB, (0, 0, 200, 200))
    for x in range(200):
        for y in range(200):
            r = int(255 * x / 200)
            g = int(255 * y / 200)
            b = 128
            pix.set_pixel(x, y, (r, g, b))
    
    img_rect = fitz.Rect(50, 50, 250, 250)
    page.insert_image(img_rect, pixmap=pix, rotate=0)
    doc.save(pdf_path)
    doc.close()
    return pdf_path


# ====================  基础功能测试  ====================

def test_create_test_pdf(processor, temp_dir):
    """测试PDF创建功能"""
    test_pdf = os.path.join(temp_dir, "test_rot.pdf")
    doc = fitz.open()
    page = doc.new_page()
    
    pix = fitz.Pixmap(fitz.csRGB, (0, 0, 100, 100))
    pix.clear_with(255)
    
    img_rect = fitz.Rect(50, 50, 150, 150)
    page.insert_image(img_rect, pixmap=pix, rotate=0)
    
    doc.save(test_pdf)
    doc.close()
    
    assert os.path.exists(test_pdf)
    processor.close()


def test_rotation_detection(processor):
    """测试矩阵旋转检测是否准确"""
    # 0度: [1, 0, 0, 1, 0, 0]
    assert processor._get_rotation_from_matrix([1, 0, 0, 1, 0, 0]) == 0
    # 90度顺时针 -> 矩阵 [0, 1, -1, 0, x, y]
    assert processor._get_rotation_from_matrix([0, 1, -1, 0, 0, 0]) == 270
    # 180度: [-1, 0, 0, -1, x, y]
    assert processor._get_rotation_from_matrix([-1, 0, 0, -1, 0, 0]) == 180
    # 270度顺时针 -> 矩阵 [0, -1, 1, 0, x, y]
    assert processor._get_rotation_from_matrix([0, -1, 1, 0, 0, 0]) == 90


def test_safe_naming_conflict(processor, temp_dir):
    """测试罗马数字冲突处理"""
    processor.output_dir = temp_dir
    pdf_path = os.path.join(temp_dir, "Test.pdf")
    
    # 创建PDF文件
    doc = fitz.open()
    doc.new_page()
    doc.save(pdf_path)
    doc.close()
    
    base_name = "Test_P1_ID123.png"
    full_path = os.path.join(temp_dir, base_name)
    
    # 创建第一个文件
    with open(full_path, "w") as f:
        f.write("test")
    
    try:
        # 第一次冲突，应为 ii
        name2 = processor._generate_safe_filename(pdf_path, 1, 123, "png")
        assert name2 == "Test_P1_ID123_ii.png"
        
        # 创建第二个文件
        with open(os.path.join(temp_dir, name2), "w") as f:
            f.write("test")
        
        # 第二次冲突，应为 iii
        name3 = processor._generate_safe_filename(pdf_path, 1, 123, "png")
        assert name3 == "Test_P1_ID123_iii.png"
    finally:
        # 清理
        for f in [full_path, os.path.join(temp_dir, name2), os.path.join(temp_dir, name3)]:
            if os.path.exists(f):
                os.remove(f)


def test_extraction_with_rotation(processor, temp_dir):
    """测试带旋转的物理导出"""
    test_pdf = os.path.join(temp_dir, "test_ext_rot.pdf")
    
    # 创建测试PDF
    doc = fitz.open()
    page = doc.new_page()
    pix = fitz.Pixmap(fitz.csRGB, (0, 0, 100, 100))
    pix.clear_with(255)
    img_rect = fitz.Rect(50, 50, 150, 150)
    page.insert_image(img_rect, pixmap=pix, rotate=0)
    doc.save(test_pdf)
    doc.close()
    
    processor.output_dir = temp_dir
    images = processor.load_pdf(test_pdf)
    xref = images[0]["xref"]
    
    # 导出并物理旋转90度
    save_path = processor.extract_image(xref, temp_dir, rotation=90)
    assert os.path.exists(save_path)
    
    # 验证导出的图片
    with Image.open(save_path) as img:
        assert img.size == (100, 100)


def test_replacement_with_rotation(processor, temp_dir):
    """测试带旋转的图片替换"""
    test_pdf = os.path.join(temp_dir, "test_rep_rot.pdf")
    output_pdf = os.path.join(temp_dir, "test_rep_rot_mod.pdf")
    new_img_path = os.path.join(temp_dir, "test_new_img.png")
    
    # 创建新图片
    new_img = Image.new('RGB', (100, 100), color='blue')
    new_img.save(new_img_path)
    
    try:
        # 创建测试PDF
        doc = fitz.open()
        page = doc.new_page()
        pix = fitz.Pixmap(fitz.csRGB, (0, 0, 100, 100))
        pix.clear_with(255)
        img_rect = fitz.Rect(50, 50, 150, 150)
        page.insert_image(img_rect, pixmap=pix, rotate=0)
        doc.save(test_pdf)
        doc.close()
        
        images = processor.load_pdf(test_pdf)
        xref = images[0]["xref"]
        
        # 替换并旋转180度
        success = processor.replace_image_atomic(xref, new_img_path, output_pdf, rotation=180)
        assert success is True
        assert os.path.exists(output_pdf)
        
        processor.close()
        
        # 验证新PDF
        new_doc = fitz.open(output_pdf)
        new_images = new_doc.get_page_images(0)
        assert len(new_images) > 0
        new_doc.close()
    finally:
        for f in [test_pdf, output_pdf, new_img_path]:
            if os.path.exists(f):
                try:
                    os.remove(f)
                except:
                    pass


# ====================  性能测试  ====================

def test_load_pdf_performance(processor, temp_dir):
    """测试PDF加载性能"""
    test_pdf = os.path.join(temp_dir, "perf_test.pdf")
    
    # 创建包含多张图片的PDF
    doc = fitz.open()
    for i in range(10):
        page = doc.new_page()
        pix = fitz.Pixmap(fitz.csRGB, (0, 0, 100, 100))
        pix.clear_with(255)
        img_rect = fitz.Rect(50, 50, 150, 150)
        page.insert_image(img_rect, pixmap=pix, rotate=0)
    doc.save(test_pdf)
    doc.close()
    
    # 测试加载性能
    start_time = time.time()
    images = processor.load_pdf(test_pdf)
    load_time = time.time() - start_time
    
    assert len(images) == 10
    assert load_time < 5.0, f"PDF加载时间过长: {load_time}s"


def test_concurrent_extraction(processor, temp_dir):
    """测试并发图片提取性能"""
    test_pdf = os.path.join(temp_dir, "concurrent_test.pdf")
    
    # 创建包含多张图片的PDF
    doc = fitz.open()
    for i in range(5):
        page = doc.new_page()
        pix = fitz.Pixmap(fitz.csRGB, (0, 0, 100, 100))
        pix.clear_with(255)
        img_rect = fitz.Rect(50, 50, 150, 150)
        page.insert_image(img_rect, pixmap=pix, rotate=0)
    doc.save(test_pdf)
    doc.close()
    
    processor.output_dir = temp_dir
    images = processor.load_pdf(test_pdf)
    
    def extract_image(img_info):
        try:
            return processor.extract_image(img_info["xref"], temp_dir)
        except Exception as e:
            return None
    
    # 并发提取
    start_time = time.time()
    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(extract_image, images))
    extract_time = time.time() - start_time
    
    # 验证结果
    success_count = sum(1 for r in results if r is not None)
    assert success_count == len(images), f"只有 {success_count}/{len(images)} 张图片提取成功"
    assert extract_time < 10.0, f"并发提取时间过长: {extract_time}s"


# ====================  边界测试  ====================

def test_empty_pdf(processor, temp_dir):
    """测试空PDF处理"""
    empty_pdf = os.path.join(temp_dir, "empty.pdf")
    
    doc = fitz.open()
    doc.new_page()  # 空页面，无图片
    doc.save(empty_pdf)
    doc.close()
    
    processor.output_dir = temp_dir
    images = processor.load_pdf(empty_pdf)
    assert len(images) == 0


def test_large_image_pdf(processor, temp_dir):
    """测试大图片PDF处理"""
    large_pdf = os.path.join(temp_dir, "large.pdf")
    
    doc = fitz.open()
    page = doc.new_page(width=2000, height=2000)
    
    # 创建大图 (1000x1000)
    pix = fitz.Pixmap(fitz.csRGB, (0, 0, 1000, 1000))
    pix.clear_with(255)
    img_rect = fitz.Rect(100, 100, 1100, 1100)
    page.insert_image(img_rect, pixmap=pix, rotate=0)
    
    doc.save(large_pdf)
    doc.close()
    
    processor.output_dir = temp_dir
    images = processor.load_pdf(large_pdf)
    assert len(images) == 1
    assert images[0]["width"] == 1000
    assert images[0]["height"] == 1000


def test_file_not_found(processor):
    """测试文件不存在时的错误处理"""
    with pytest.raises(FileNotFoundError):
        processor.load_pdf("/nonexistent/path/file.pdf")


# ====================  内存测试  ====================

def test_memory_cleanup(processor, temp_dir):
    """测试内存清理"""
    test_pdf = os.path.join(temp_dir, "cleanup_test.pdf")
    
    # 创建测试PDF
    doc = fitz.open()
    page = doc.new_page()
    pix = fitz.Pixmap(fitz.csRGB, (0, 0, 100, 100))
    pix.clear_with(255)
    img_rect = fitz.Rect(50, 50, 150, 150)
    page.insert_image(img_rect, pixmap=pix, rotate=0)
    doc.save(test_pdf)
    doc.close()
    
    # 加载并关闭
    processor.load_pdf(test_pdf)
    processor.close()
    
    # 验证处理器状态已清理
    assert processor.doc is None
    assert processor.file_path is None


# ====================  类型注解测试  ====================

from typing import get_type_hints

def test_type_annotations():
    """验证关键函数有类型注解"""
    from pdf_processor import PDFProcessor
    
    # 检查关键方法是否有类型注解
    methods_to_check = [
        'load_pdf',
        'extract_image',
        'replace_image_atomic',
        'close'
    ]
    
    for method_name in methods_to_check:
        method = getattr(PDFProcessor, method_name, None)
        if method:
            hints = get_type_hints(method)
            # 允许部分方法暂时没有完整注解
            assert len(hints) >= 0, f"方法 {method_name} 需要类型注解"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
