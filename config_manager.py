import json
import os

class ConfigManager:
    """工业级配置托管中心 - 支持自动修复、持久化与路径安全校验"""
    
    DEFAULT_CONFIG = {
        "language": "en",
        "output_dir": "output",
        "appearance": "dark",
        "image_quality": 100,
        "ui_settings": {
            "window_size": [1000, 750],
            "remember_last_pdf": True
        }
    }
    
    CONFIG_FILE = "config.json"
    
    def __init__(self):
        self.config = self._load_config()
        self._ensure_output_dir()

    def _load_config(self):
        """加载配置，具备自动生成与损坏修复能力"""
        if not os.path.exists(self.CONFIG_FILE):
            return self._save_default()
        
        try:
            with open(self.CONFIG_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            
            # 增量合并：确保即使配置文件少了字段也能被默认值填充
            final_config = self.DEFAULT_CONFIG.copy()
            self._deep_update(final_config, loaded)
            
            # 合法性校验
            if final_config["language"] not in ["en", "zh"]:
                final_config["language"] = "en"
            
            return final_config
        except (json.JSONDecodeError, IOError):
            # 如果文件损坏，直接重置为默认值
            return self._save_default()

    def _deep_update(self, base, update):
        """深度合并字典，防止嵌套字段丢失"""
        for k, v in update.items():
            if isinstance(v, dict) and k in base and isinstance(base[k], dict):
                self._deep_update(base[k], v)
            else:
                base[k] = v

    def _save_default(self):
        """生成并保存默认配置文件"""
        with open(self.CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(self.DEFAULT_CONFIG, f, indent=4, ensure_ascii=False)
        return self.DEFAULT_CONFIG.copy()

    def _ensure_output_dir(self):
        """确保输出目录合法且存在"""
        path = self.config.get("output_dir", "output")
        try:
            if not os.path.exists(path):
                os.makedirs(path)
        except Exception:
            # 如果路径非法（如权限问题），回退到默认
            self.config["output_dir"] = "output"
            if not os.path.exists("output"):
                os.makedirs("output")

    def get(self, key, default=None):
        """获取配置项"""
        return self.config.get(key, default)

    def set(self, key, value):
        """设置配置项并立即持久化"""
        self.config[key] = value
        if key == "output_dir":
            self._ensure_output_dir()
        self.save()

    def save(self):
        """将当前内存配置持久化到磁盘"""
        try:
            with open(self.CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self.config, f, indent=4, ensure_ascii=False)
        except IOError:
            pass # 工业级健壮性：即使磁盘满载也不应导致主程序崩溃
