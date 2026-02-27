"""
pdf6pro - 批量处理模块
功能：批量提取、批量替换、批量转换
作者：Wenxi
"""

import os
import json
import time
from typing import List, Dict, Optional, Callable
from dataclasses import dataclass, asdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import threading

from pdf_processor import PDFProcessor


@dataclass
class BatchTask:
    """批处理任务定义"""
    pdf_path: str
    operation: str  # 'extract', 'replace', 'convert'
    params: Dict
    output_dir: Optional[str] = None
    priority: int = 0  # 优先级，数字越小优先级越高


@dataclass
class BatchResult:
    """批处理结果"""
    task: BatchTask
    success: bool
    message: str
    output_files: List[str]
    duration: float
    error: Optional[str] = None


class BatchProcessor:
    """PDF批量处理器"""
    
    def __init__(
        self,
        max_workers: int = 4,
        output_dir: str = "batch_output",
        progress_callback: Optional[Callable] = None
    ):
        self.max_workers = max_workers
        self.output_dir = output_dir
        self.progress_callback = progress_callback
        self.results: List[BatchResult] = []
        self._stop_event = threading.Event()
        
        # 确保输出目录存在
        os.makedirs(output_dir, exist_ok=True)
    
    def _get_pdf_files(self, path: str, recursive: bool = False) -> List[str]:
        """获取PDF文件列表"""
        pdf_files = []
        
        if os.path.isfile(path) and path.lower().endswith('.pdf'):
            return [path]
        
        if os.path.isdir(path):
            if recursive:
                for root, _, files in os.walk(path):
                    for file in files:
                        if file.lower().endswith('.pdf'):
                            pdf_files.append(os.path.join(root, file))
            else:
                for file in os.listdir(path):
                    if file.lower().endswith('.pdf'):
                        pdf_files.append(os.path.join(path, file))
        
        return sorted(pdf_files)
    
    def _process_single_task(self, task: BatchTask) -> BatchResult:
        """处理单个任务"""
        start_time = time.time()
        output_files = []
        
        try:
            processor = PDFProcessor(
                output_dir=task.output_dir or self.output_dir
            )
            
            if task.operation == 'extract':
                result = self._extract_operation(processor, task, output_files)
            elif task.operation == 'replace':
                result = self._replace_operation(processor, task, output_files)
            elif task.operation == 'convert':
                result = self._convert_operation(processor, task, output_files)
            else:
                result = BatchResult(
                    task=task,
                    success=False,
                    message=f"未知操作: {task.operation}",
                    output_files=[],
                    duration=time.time() - start_time,
                    error="Invalid operation"
                )
            
            processor.close()
            return result
            
        except Exception as e:
            return BatchResult(
                task=task,
                success=False,
                message=f"处理失败: {str(e)}",
                output_files=output_files,
                duration=time.time() - start_time,
                error=str(e)
            )
    
    def _extract_operation(
        self,
        processor: PDFProcessor,
        task: BatchTask,
        output_files: List[str]
    ) -> BatchResult:
        """执行提取操作"""
        images = processor.load_pdf(task.pdf_path)
        
        rotation = task.params.get('rotation', 0)
        custom_names = task.params.get('custom_names', {})
        
        for img in images:
            xref = img['xref']
            custom_name = custom_names.get(str(xref))
            
            save_path = processor.extract_image(
                xref,
                rotation=rotation,
                custom_name=custom_name
            )
            
            if save_path:
                output_files.append(save_path)
        
        return BatchResult(
            task=task,
            success=True,
            message=f"成功提取 {len(output_files)} 张图片",
            output_files=output_files,
            duration=0
        )
    
    def _replace_operation(
        self,
        processor: PDFProcessor,
        task: BatchTask,
        output_files: List[str]
    ) -> BatchResult:
        """执行替换操作"""
        images = processor.load_pdf(task.pdf_path)
        replacements = task.params.get('replacements', [])
        rotation = task.params.get('rotation', 0)
        
        success_count = 0
        for replacement in replacements:
            xref = replacement.get('xref')
            new_image = replacement.get('new_image')
            
            if xref and new_image and os.path.exists(new_image):
                output_path = os.path.join(
                    self.output_dir,
                    f"MOD_{os.path.basename(task.pdf_path)}"
                )
                
                if processor.replace_image_atomic(xref, new_image, output_path, rotation):
                    success_count += 1
                    if output_path not in output_files:
                        output_files.append(output_path)
        
        return BatchResult(
            task=task,
            success=success_count > 0,
            message=f"成功替换 {success_count}/{len(replacements)} 张图片",
            output_files=output_files,
            duration=0
        )
    
    def _convert_operation(
        self,
        processor: PDFProcessor,
        task: BatchTask,
        output_files: List[str]
    ) -> BatchResult:
        """执行转换操作（提取所有图片为指定格式）"""
        images = processor.load_pdf(task.pdf_path)
        target_format = task.params.get('format', 'png').lower()
        
        from PIL import Image
        import io
        
        for img in images:
            xref = img['xref']
            save_path = processor.extract_image(xref)
            
            if save_path and os.path.exists(save_path):
                # 转换格式
                if target_format != img['ext'].lower():
                    base_name = os.path.splitext(save_path)[0]
                    new_path = f"{base_name}.{target_format}"
                    
                    with Image.open(save_path) as im:
                        im.save(new_path, target_format.upper())
                    
                    os.remove(save_path)
                    output_files.append(new_path)
                else:
                    output_files.append(save_path)
        
        return BatchResult(
            task=task,
            success=True,
            message=f"成功转换 {len(output_files)} 张图片为 {target_format} 格式",
            output_files=output_files,
            duration=0
        )
    
    def process_tasks(self, tasks: List[BatchTask]) -> List[BatchResult]:
        """
        批量处理任务
        
        Args:
            tasks: 任务列表
        
        Returns:
            处理结果列表
        """
        self.results = []
        self._stop_event.clear()
        
        total = len(tasks)
        completed = 0
        
        # 按优先级排序
        tasks = sorted(tasks, key=lambda t: t.priority)
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            future_to_task = {
                executor.submit(self._process_single_task, task): task
                for task in tasks
            }
            
            for future in as_completed(future_to_task):
                if self._stop_event.is_set():
                    executor.shutdown(wait=False)
                    break
                
                result = future.result()
                self.results.append(result)
                completed += 1
                
                # 回调进度
                if self.progress_callback:
                    self.progress_callback(completed, total, result)
        
        return self.results
    
    def process_directory(
        self,
        directory: str,
        operation: str,
        params: Dict,
        recursive: bool = False
    ) -> List[BatchResult]:
        """
        处理整个目录
        
        Args:
            directory: 目录路径
            operation: 操作类型
            params: 操作参数
            recursive: 是否递归处理子目录
        """
        pdf_files = self._get_pdf_files(directory, recursive)
        
        tasks = [
            BatchTask(
                pdf_path=pdf,
                operation=operation,
                params=params,
                output_dir=os.path.join(
                    self.output_dir,
                    os.path.splitext(os.path.basename(pdf))[0]
                )
            )
            for pdf in pdf_files
        ]
        
        return self.process_tasks(tasks)
    
    def stop(self):
        """停止批处理"""
        self._stop_event.set()
    
    def get_summary(self) -> Dict:
        """获取批处理摘要"""
        total = len(self.results)
        successful = sum(1 for r in self.results if r.success)
        failed = total - successful
        total_duration = sum(r.duration for r in self.results)
        total_files = sum(len(r.output_files) for r in self.results)
        
        return {
            "total_tasks": total,
            "successful": successful,
            "failed": failed,
            "success_rate": f"{(successful/total*100):.1f}%" if total > 0 else "0%",
            "total_duration": f"{total_duration:.2f}s",
            "total_output_files": total_files,
            "results": [asdict(r) for r in self.results]
        }
    
    def export_report(self, output_path: Optional[str] = None) -> str:
        """导出处理报告"""
        if output_path is None:
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            output_path = os.path.join(self.output_dir, f"batch_report_{timestamp}.json")
        
        summary = self.get_summary()
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        
        return output_path


# 便捷函数
def batch_extract(
    source: str,
    output_dir: str = "extracted",
    rotation: int = 0,
    recursive: bool = False,
    max_workers: int = 4
) -> List[BatchResult]:
    """
    便捷函数：批量提取PDF图片
    
    Args:
        source: PDF文件或目录
        output_dir: 输出目录
        rotation: 旋转角度
        recursive: 是否递归处理
        max_workers: 并发数
    """
    processor = BatchProcessor(
        max_workers=max_workers,
        output_dir=output_dir
    )
    
    if os.path.isdir(source):
        return processor.process_directory(
            source,
            'extract',
            {'rotation': rotation},
            recursive
        )
    else:
        task = BatchTask(
            pdf_path=source,
            operation='extract',
            params={'rotation': rotation},
            output_dir=output_dir
        )
        return processor.process_tasks([task])


def batch_convert(
    source: str,
    target_format: str = 'png',
    output_dir: str = "converted",
    recursive: bool = False,
    max_workers: int = 4
) -> List[BatchResult]:
    """
    便捷函数：批量转换PDF图片格式
    
    Args:
        source: PDF文件或目录
        target_format: 目标格式 (png, jpg, bmp, etc.)
        output_dir: 输出目录
        recursive: 是否递归处理
        max_workers: 并发数
    """
    processor = BatchProcessor(
        max_workers=max_workers,
        output_dir=output_dir
    )
    
    if os.path.isdir(source):
        return processor.process_directory(
            source,
            'convert',
            {'format': target_format},
            recursive
        )
    else:
        task = BatchTask(
            pdf_path=source,
            operation='convert',
            params={'format': target_format},
            output_dir=output_dir
        )
        return processor.process_tasks([task])


if __name__ == "__main__":
    # 示例用法
    print("pdf6pro Batch Processor")
    print("=" * 50)
    
    # 示例：批量提取
    # results = batch_extract("./test_pdfs", output_dir="./extracted")
    # print(f"Processed {len(results)} files")
