"""
AI 目标检测模块
基于 YOLO 模型实现屏幕元素智能识别
"""

import os
import sys
import time
import threading
from typing import List, Dict, Optional, Tuple, Any
from dataclasses import dataclass

# 尝试导入截图库
try:
    from PIL import Image, ImageDraw, ImageGrab
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False
    Image = None
    ImageDraw = None
    ImageGrab = None

# 尝试导入 pyautogui
try:
    import pyautogui
    PYAUTOGUI_AVAILABLE = True
except ImportError:
    PYAUTOGUI_AVAILABLE = False
    pyautogui = None

# 尝试导入 numpy
try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False
    np = None

# 尝试导入 ultralytics YOLO (优先)
try:
    from ultralytics import YOLO
    ULTRALYTICS_AVAILABLE = True
except ImportError:
    ULTRALYTICS_AVAILABLE = False
    YOLO = None

# 尝试导入 onnxruntime (降级)
try:
    import onnxruntime as ort
    ONNX_AVAILABLE = True
except ImportError:
    ONNX_AVAILABLE = False
    ort = None

# 尝试导入 OpenCV DNN (最后降级)
try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False
    cv2 = None


# 预定义 UI 元素类别
DEFAULT_UI_CLASSES = [
    "button", "textbox", "checkbox", "radio", "dropdown",
    "link", "icon", "menu", "tab", "scrollbar"
]


@dataclass
class DetectionResult:
    """检测结果数据类"""
    label: str
    confidence: float
    bbox: List[int]  # [x1, y1, x2, y2]
    center: List[int]  # [cx, cy]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "class": self.label,
            "confidence": self.confidence,
            "bbox": self.bbox,
            "center": self.center,
        }


class AiDetector:
    """
    AI 目标检测器
    基于 YOLO 模型实现屏幕元素智能识别，对标按键精灵 YOLOv8 AI 模型
    """

    def __init__(self, model_path: str = None, confidence: float = 0.5):
        """
        初始化 AI 检测器

        Args:
            model_path: 模型文件路径 (.pt, .onnx, .weights)
            confidence: 置信度阈值 (0-1)
        """
        self.model_path = model_path
        self.confidence_threshold = confidence
        self._model = None
        self._model_type: Optional[str] = None  # 'ultralytics' | 'onnx' | 'opencv' | None
        self._classes: List[str] = []
        self._lock = threading.Lock()

        # 加载自定义类别文件
        self._load_classes()

        # 如果提供了模型路径，自动加载
        if model_path and os.path.exists(model_path):
            self.load_model(model_path)

    def _load_classes(self, classes_file: str = None):
        """
        加载类别名称列表

        Args:
            classes_file: 类别文件路径，默认查找同级目录 classes.txt
        """
        if classes_file is None:
            # 尝试查找默认 classes.txt
            script_dir = os.path.dirname(os.path.abspath(__file__))
            classes_file = os.path.join(script_dir, "classes.txt")

        if os.path.exists(classes_file):
            try:
                with open(classes_file, "r", encoding="utf-8") as f:
                    self._classes = [line.strip() for line in f if line.strip()]
            except Exception as e:
                print(f"[AiDetector] 读取类别文件失败: {e}")
                self._classes = DEFAULT_UI_CLASSES.copy()
        else:
            self._classes = DEFAULT_UI_CLASSES.copy()

    def load_model(self, model_path: str) -> bool:
        """
        加载 YOLO 模型

        加载优先级:
            1. ultralytics YOLO (.pt)
            2. onnxruntime (.onnx)
            3. OpenCV DNN (.weights + .cfg)

        Args:
            model_path: 模型文件路径

        Returns:
            True 表示加载成功
        """
        if not os.path.exists(model_path):
            print(f"[AiDetector] 模型文件不存在: {model_path}")
            return False

        ext = os.path.splitext(model_path)[1].lower()

        # 1. 优先尝试 ultralytics
        if ext in (".pt", ".pth") and ULTRALYTICS_AVAILABLE:
            return self._load_ultralytics(model_path)

        # 2. 降级尝试 onnxruntime
        if ext == ".onnx" and ONNX_AVAILABLE:
            return self._load_onnx(model_path)

        # 3. 最后尝试 OpenCV DNN
        if ext in (".weights", ".cfg") and CV2_AVAILABLE:
            if ext == ".weights":
                cfg_path = model_path.replace(".weights", ".cfg")
            else:
                cfg_path = model_path
                model_path = model_path.replace(".cfg", ".weights")
            if os.path.exists(cfg_path) and os.path.exists(model_path):
                return self._load_opencv(model_path, cfg_path)

        # 如果扩展名匹配但对应库未安装
        if ext in (".pt", ".pth") and not ULTRALYTICS_AVAILABLE:
            print("[AiDetector] 检测到 .pt 模型，但 ultralytics 未安装")
            self._print_install_guide("ultralytics")
        elif ext == ".onnx" and not ONNX_AVAILABLE:
            print("[AiDetector] 检测到 .onnx 模型，但 onnxruntime 未安装")
            self._print_install_guide("onnxruntime")
        elif ext in (".weights", ".cfg") and not CV2_AVAILABLE:
            print("[AiDetector] 检测到 OpenCV 模型，但 opencv-python 未安装")
            self._print_install_guide("opencv")
        else:
            print(f"[AiDetector] 不支持的模型格式: {ext}")

        return False

    def _load_ultralytics(self, model_path: str) -> bool:
        """加载 ultralytics YOLO 模型"""
        try:
            self._model = YOLO(model_path)
            self._model_type = "ultralytics"
            # 尝试读取模型内置类别
            if hasattr(self._model, "names") and self._model.names:
                self._classes = list(self._model.names.values())
            print(f"[AiDetector] Ultralytics YOLO 模型加载成功: {model_path}")
            return True
        except Exception as e:
            print(f"[AiDetector] Ultralytics 加载失败: {e}")
            return False

    def _load_onnx(self, model_path: str) -> bool:
        """加载 ONNX 模型"""
        try:
            self._model = ort.InferenceSession(model_path)
            self._model_type = "onnx"
            print(f"[AiDetector] ONNX 模型加载成功: {model_path}")
            return True
        except Exception as e:
            print(f"[AiDetector] ONNX 加载失败: {e}")
            return False

    def _load_opencv(self, weights_path: str, cfg_path: str) -> bool:
        """加载 OpenCV DNN 模型"""
        try:
            self._model = cv2.dnn.readNetFromDarknet(cfg_path, weights_path)
            self._model_type = "opencv"
            print(f"[AiDetector] OpenCV DNN 模型加载成功: {weights_path}")
            return True
        except Exception as e:
            print(f"[AiDetector] OpenCV DNN 加载失败: {e}")
            return False

    def is_available(self) -> bool:
        """
        检查检测器是否可用

        Returns:
            True 表示模型已加载且可用
        """
        return self._model is not None

    def get_model_info(self) -> Dict[str, Any]:
        """
        获取当前模型信息

        Returns:
            包含模型类型、路径、类别数等信息的字典
        """
        return {
            "available": self.is_available(),
            "model_type": self._model_type,
            "model_path": self.model_path,
            "confidence_threshold": self.confidence_threshold,
            "classes": self._classes,
            "class_count": len(self._classes),
            "backend": self._get_backend_info(),
        }

    def _get_backend_info(self) -> Dict[str, bool]:
        """获取后端依赖信息"""
        return {
            "ultralytics": ULTRALYTICS_AVAILABLE,
            "onnxruntime": ONNX_AVAILABLE,
            "opencv": CV2_AVAILABLE,
            "numpy": NUMPY_AVAILABLE,
            "pillow": PIL_AVAILABLE,
            "pyautogui": PYAUTOGUI_AVAILABLE,
        }

    def set_confidence(self, threshold: float):
        """
        设置置信度阈值

        Args:
            threshold: 新的置信度阈值 (0-1)
        """
        self.confidence_threshold = max(0.0, min(1.0, threshold))
        print(f"[AiDetector] 置信度阈值已设置为: {self.confidence_threshold}")

    def detect_screen(self, region: Tuple[int, int, int, int] = None,
                      classes: List[str] = None) -> List[Dict[str, Any]]:
        """
        检测屏幕区域

        Args:
            region: 屏幕区域 (left, top, right, bottom)，None 表示全屏
            classes: 指定要检测的类别列表，None 表示检测所有类别

        Returns:
            检测结果列表，每个结果包含 class, confidence, bbox, center
        """
        if not self.is_available():
            print("[AiDetector] 模型未加载，无法进行检测")
            self._print_install_guide()
            return []

        # 截取屏幕
        screenshot = self._capture_screen(region)
        if screenshot is None:
            return []

        return self._detect_image_impl(screenshot, classes)

    def detect_image(self, image_path: str,
                     classes: List[str] = None) -> List[Dict[str, Any]]:
        """
        检测本地图片

        Args:
            image_path: 图片文件路径
            classes: 指定要检测的类别列表，None 表示检测所有类别

        Returns:
            检测结果列表
        """
        if not self.is_available():
            print("[AiDetector] 模型未加载，无法进行检测")
            self._print_install_guide()
            return []

        if not os.path.exists(image_path):
            print(f"[AiDetector] 图片文件不存在: {image_path}")
            return []

        try:
            if PIL_AVAILABLE:
                image = Image.open(image_path).convert("RGB")
            elif CV2_AVAILABLE:
                image = cv2.imread(image_path)
                if image is not None:
                    image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            else:
                print("[AiDetector] 没有可用的图像读取库")
                return []
        except Exception as e:
            print(f"[AiDetector] 读取图片失败: {e}")
            return []

        return self._detect_image_impl(image, classes)

    def _capture_screen(self, region: Tuple[int, int, int, int] = None):
        """
        截取屏幕

        Args:
            region: (left, top, right, bottom)

        Returns:
            PIL.Image 或 numpy.ndarray
        """
        if PIL_AVAILABLE and ImageGrab is not None:
            try:
                return ImageGrab.grab(bbox=region)
            except Exception as e:
                print(f"[AiDetector] PIL 截图失败: {e}")

        if PYAUTOGUI_AVAILABLE and pyautogui is not None:
            try:
                if region:
                    return pyautogui.screenshot(region=region)
                return pyautogui.screenshot()
            except Exception as e:
                print(f"[AiDetector] pyautogui 截图失败: {e}")

        print("[AiDetector] 没有可用的截图库，请安装 Pillow 或 pyautogui")
        return None

    def _detect_image_impl(self, image, classes: List[str] = None) -> List[Dict[str, Any]]:
        """
        使用已加载的模型检测图像

        Args:
            image: PIL.Image 或 numpy.ndarray
            classes: 类别过滤列表

        Returns:
            检测结果列表
        """
        with self._lock:
            if self._model_type == "ultralytics":
                results = self._detect_ultralytics(image)
            elif self._model_type == "onnx":
                results = self._detect_onnx(image)
            elif self._model_type == "opencv":
                results = self._detect_opencv(image)
            else:
                return []

        # 按类别过滤
        if classes:
            results = [r for r in results if r["class"] in classes]

        return results

    def _detect_ultralytics(self, image) -> List[Dict[str, Any]]:
        """使用 ultralytics 进行检测"""
        results = []
        try:
            # 转换为 numpy 数组
            if PIL_AVAILABLE and isinstance(image, Image.Image):
                img_array = np.array(image)
            else:
                img_array = image

            # 运行检测
            detections = self._model(img_array, verbose=False)

            for det in detections:
                boxes = det.boxes
                if boxes is None:
                    continue

                for box in boxes:
                    conf = float(box.conf[0])
                    if conf < self.confidence_threshold:
                        continue

                    cls_id = int(box.cls[0])
                    label = self._classes[cls_id] if cls_id < len(self._classes) else f"class_{cls_id}"

                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    cx, cy = (x1 + x2) // 2, (y1 + y2) // 2

                    results.append({
                        "class": label,
                        "confidence": round(conf, 4),
                        "bbox": [x1, y1, x2, y2],
                        "center": [cx, cy],
                    })
        except Exception as e:
            print(f"[AiDetector] Ultralytics 检测失败: {e}")

        return results

    def _detect_onnx(self, image) -> List[Dict[str, Any]]:
        """使用 ONNX Runtime 进行检测"""
        results = []
        try:
            if PIL_AVAILABLE and isinstance(image, Image.Image):
                img_array = np.array(image)
            else:
                img_array = image

            # 预处理
            input_shape = self._model.get_inputs()[0].shape
            h, w = input_shape[2], input_shape[3]

            img_resized = cv2.resize(img_array, (w, h))
            img_rgb = cv2.cvtColor(img_resized, cv2.COLOR_RGB2BGR)
            img_input = img_rgb.transpose(2, 0, 1).astype(np.float32) / 255.0
            img_input = np.expand_dims(img_input, axis=0)

            # 推理
            input_name = self._model.get_inputs()[0].name
            outputs = self._model.run(None, {input_name: img_input})

            # 解析输出 (假设为 YOLOv5/v8 格式)
            # 这里使用简化的后处理逻辑
            results = self._parse_yolo_output(outputs, img_array.shape[:2], (h, w))
        except Exception as e:
            print(f"[AiDetector] ONNX 检测失败: {e}")

        return results

    def _detect_opencv(self, image) -> List[Dict[str, Any]]:
        """使用 OpenCV DNN 进行检测"""
        results = []
        try:
            if PIL_AVAILABLE and isinstance(image, Image.Image):
                img_array = np.array(image)
                img_bgr = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)
            else:
                img_bgr = image if len(image.shape) == 3 and image.shape[2] == 3 else cv2.cvtColor(image, cv2.COLOR_RGB2BGR)

            h, w = img_bgr.shape[:2]
            blob = cv2.dnn.blobFromImage(img_bgr, 1 / 255.0, (416, 416), swapRB=True, crop=False)
            self._model.setInput(blob)
            outputs = self._model.forward(self._get_opencv_output_layers())

            boxes = []
            confidences = []
            class_ids = []

            for output in outputs:
                for detection in output:
                    scores = detection[5:]
                    class_id = np.argmax(scores)
                    confidence = scores[class_id]

                    if confidence > self.confidence_threshold:
                        center_x = int(detection[0] * w)
                        center_y = int(detection[1] * h)
                        width = int(detection[2] * w)
                        height = int(detection[3] * h)
                        x = int(center_x - width / 2)
                        y = int(center_y - height / 2)

                        boxes.append([x, y, width, height])
                        confidences.append(float(confidence))
                        class_ids.append(class_id)

            # NMS
            if boxes:
                indices = cv2.dnn.NMSBoxes(boxes, confidences, self.confidence_threshold, 0.4)
                if len(indices) > 0:
                    for i in indices.flatten():
                        x, y, bw, bh = boxes[i]
                        x1, y1, x2, y2 = x, y, x + bw, y + bh
                        label = self._classes[class_ids[i]] if class_ids[i] < len(self._classes) else f"class_{class_ids[i]}"
                        results.append({
                            "class": label,
                            "confidence": round(confidences[i], 4),
                            "bbox": [x1, y1, x2, y2],
                            "center": [(x1 + x2) // 2, (y1 + y2) // 2],
                        })
        except Exception as e:
            print(f"[AiDetector] OpenCV DNN 检测失败: {e}")

        return results

    def _get_opencv_output_layers(self):
        """获取 OpenCV DNN 输出层名称"""
        layer_names = self._model.getLayerNames()
        output_layers = [layer_names[i - 1] for i in self._model.getUnconnectedOutLayers()]
        return output_layers

    def _parse_yolo_output(self, outputs, orig_shape, input_shape) -> List[Dict[str, Any]]:
        """
        解析 YOLO 模型输出 (简化版)

        Args:
            outputs: 模型原始输出
            orig_shape: 原始图像尺寸 (h, w)
            input_shape: 输入尺寸 (h, w)

        Returns:
            解析后的检测结果
        """
        results = []
        # ONNX 输出格式因模型而异，这里提供通用解析框架
        # 实际使用时需根据具体模型调整
        try:
            # 假设输出为 [batch, num_predictions, num_classes + 5]
            predictions = outputs[0][0]  # 取第一个 batch

            orig_h, orig_w = orig_shape
            input_h, input_w = input_shape
            scale_x = orig_w / input_w
            scale_y = orig_h / input_h

            for pred in predictions:
                if len(pred) < 6:
                    continue

                conf = float(pred[4])
                if conf < self.confidence_threshold:
                    continue

                class_scores = pred[5:]
                class_id = int(np.argmax(class_scores))
                class_conf = float(class_scores[class_id])
                total_conf = conf * class_conf

                if total_conf < self.confidence_threshold:
                    continue

                cx, cy, bw, bh = pred[0], pred[1], pred[2], pred[3]
                x1 = int((cx - bw / 2) * scale_x)
                y1 = int((cy - bh / 2) * scale_y)
                x2 = int((cx + bw / 2) * scale_x)
                y2 = int((cy + bh / 2) * scale_y)

                label = self._classes[class_id] if class_id < len(self._classes) else f"class_{class_id}"
                results.append({
                    "class": label,
                    "confidence": round(total_conf, 4),
                    "bbox": [x1, y1, x2, y2],
                    "center": [(x1 + x2) // 2, (y1 + y2) // 2],
                })
        except Exception as e:
            print(f"[AiDetector] 解析 YOLO 输出失败: {e}")

        return results

    def click_on(self, label: str, region: Tuple[int, int, int, int] = None,
                 button: str = "left") -> bool:
        """
        在屏幕上查找指定标签的元素并点击

        Args:
            label: 要查找的元素类别标签
            region: 搜索区域
            button: 鼠标按钮 (left/right/middle)

        Returns:
            True 表示点击成功
        """
        if not PYAUTOGUI_AVAILABLE:
            print("[AiDetector] pyautogui 未安装，无法执行点击")
            return False

        results = self.detect_screen(region=region, classes=[label])
        if not results:
            print(f"[AiDetector] 未找到标签为 '{label}' 的元素")
            return False

        # 点击置信度最高的元素
        best = max(results, key=lambda x: x["confidence"])
        cx, cy = best["center"]

        try:
            pyautogui.click(cx, cy, button=button)
            print(f"[AiDetector] 已点击 '{label}' 元素，位置: ({cx}, {cy})")
            return True
        except Exception as e:
            print(f"[AiDetector] 点击失败: {e}")
            return False

    def wait_for(self, label: str, timeout: float = 10.0,
                 region: Tuple[int, int, int, int] = None) -> Optional[Dict[str, Any]]:
        """
        等待指定元素出现

        Args:
            label: 要等待的元素标签
            timeout: 超时时间（秒）
            region: 搜索区域

        Returns:
            检测结果字典，超时返回 None
        """
        start_time = time.time()
        interval = 0.5

        while time.time() - start_time < timeout:
            results = self.detect_screen(region=region, classes=[label])
            if results:
                best = max(results, key=lambda x: x["confidence"])
                print(f"[AiDetector] 元素 '{label}' 已出现，置信度: {best['confidence']}")
                return best
            time.sleep(interval)

        print(f"[AiDetector] 等待元素 '{label}' 超时 ({timeout}s)")
        return None

    def find_all(self, label: str,
                 region: Tuple[int, int, int, int] = None) -> List[Dict[str, Any]]:
        """
        查找所有匹配的元素

        Args:
            label: 元素标签
            region: 搜索区域

        Returns:
            所有匹配结果列表
        """
        return self.detect_screen(region=region, classes=[label])

    def draw_results(self, image, results: List[Dict[str, Any]]) -> Any:
        """
        绘制检测结果到图片

        Args:
            image: PIL.Image 或 numpy.ndarray
            results: 检测结果列表

        Returns:
            绘制后的图像
        """
        if PIL_AVAILABLE and isinstance(image, Image.Image):
            return self._draw_results_pil(image, results)
        elif CV2_AVAILABLE and isinstance(image, np.ndarray):
            return self._draw_results_cv2(image, results)
        else:
            print("[AiDetector] 没有可用的绘图库")
            return image

    def _draw_results_pil(self, image: Image.Image, results: List[Dict[str, Any]]) -> Image.Image:
        """使用 PIL 绘制检测结果"""
        draw = ImageDraw.Draw(image)
        colors = [
            "red", "green", "blue", "yellow", "purple",
            "orange", "cyan", "magenta", "lime", "pink"
        ]

        for i, result in enumerate(results):
            color = colors[i % len(colors)]
            x1, y1, x2, y2 = result["bbox"]
            label = result["class"]
            conf = result["confidence"]

            # 绘制矩形
            draw.rectangle([x1, y1, x2, y2], outline=color, width=2)

            # 绘制标签
            text = f"{label}: {conf:.2f}"
            draw.text((x1, y1 - 10), text, fill=color)

        return image

    def _draw_results_cv2(self, image: np.ndarray, results: List[Dict[str, Any]]) -> np.ndarray:
        """使用 OpenCV 绘制检测结果"""
        colors = [
            (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (255, 0, 255),
            (255, 165, 0), (0, 255, 255), (255, 0, 255), (0, 255, 0), (255, 192, 203)
        ]

        for i, result in enumerate(results):
            color = colors[i % len(colors)]
            x1, y1, x2, y2 = result["bbox"]
            label = result["class"]
            conf = result["confidence"]

            # 绘制矩形
            cv2.rectangle(image, (x1, y1), (x2, y2), color, 2)

            # 绘制标签
            text = f"{label}: {conf:.2f}"
            cv2.putText(image, text, (x1, y1 - 5),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

        return image

    def _print_install_guide(self, missing: str = None):
        """
        打印安装指引

        Args:
            missing: 缺失的库名称
        """
        guide = "\n【AI 检测模块安装指引】\n"

        if missing == "ultralytics" or missing is None:
            guide += (
                "方案 1 (推荐 - YOLOv8): pip install ultralytics\n"
                "  - 支持 .pt 模型文件\n"
                "  - 首次使用会自动下载预训练模型\n"
                "  - 使用示例: detector.load_model('yolov8n.pt')\n\n"
            )

        if missing == "onnxruntime" or missing is None:
            guide += (
                "方案 2 (ONNX 推理): pip install onnxruntime\n"
                "  - 支持 .onnx 模型文件\n"
                "  - 性能较好，无需 PyTorch 依赖\n"
                "  - 使用示例: detector.load_model('model.onnx')\n\n"
            )

        if missing == "opencv" or missing is None:
            guide += (
                "方案 3 (OpenCV DNN): pip install opencv-python\n"
                "  - 支持 .weights + .cfg 模型文件\n"
                "  - 轻量级，适合旧版 YOLO 模型\n"
                "  - 使用示例: detector.load_model('yolov3.weights')\n\n"
            )

        guide += (
            "【轻量级模型下载指引】\n"
            "YOLOv8n (Nano): https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt\n"
            "  - 文件大小约 6MB，适合 CPU 实时检测\n"
            "  - 命令行下载: wget https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n.pt\n"
            "\n"
            "自定义 UI 元素检测模型:\n"
            "  1. 使用 Roboflow 标注 UI 元素数据集\n"
            "  2. 使用 Ultralytics 训练: yolo detect train data=ui.yaml model=yolov8n.pt\n"
            "  3. 导出为 .pt 或 .onnx 格式使用\n"
        )

        print(guide)


# 全局单例实例
_ai_detector_instance: Optional[AiDetector] = None


def get_ai_detector(model_path: str = None, confidence: float = 0.5) -> AiDetector:
    """获取 AiDetector 全局单例"""
    global _ai_detector_instance
    if _ai_detector_instance is None:
        _ai_detector_instance = AiDetector(model_path=model_path, confidence=confidence)
    return _ai_detector_instance


if __name__ == "__main__":
    # 简单的 CLI 测试入口
    import argparse

    parser = argparse.ArgumentParser(description="AutoClicker AI 检测器测试工具")
    parser.add_argument("--model", default=None, help="模型文件路径")
    parser.add_argument("--image", default=None, help="要检测的图片路径")
    parser.add_argument("--screen", action="store_true", help="检测屏幕")
    parser.add_argument("--region", default=None, help="屏幕区域，格式: left,top,right,bottom")
    parser.add_argument("--classes", default=None, help="指定类别，逗号分隔")
    parser.add_argument("--conf", type=float, default=0.5, help="置信度阈值")
    parser.add_argument("--save", default=None, help="保存结果图片路径")
    args = parser.parse_args()

    detector = AiDetector(model_path=args.model, confidence=args.conf)
    print(f"检测器可用: {detector.is_available()}")
    print(f"模型信息: {detector.get_model_info()}")

    if not detector.is_available():
        sys.exit(1)

    target_classes = None
    if args.classes:
        target_classes = [c.strip() for c in args.classes.split(",")]

    region = None
    if args.region:
        try:
            region = tuple(int(x.strip()) for x in args.region.split(","))
            if len(region) != 4:
                raise ValueError
        except Exception:
            print("区域格式错误，应为: left,top,right,bottom")
            sys.exit(1)

    if args.image:
        results = detector.detect_image(args.image, classes=target_classes)
        print(f"检测到 {len(results)} 个目标:")
        for r in results:
            print(f"  - {r['class']}: {r['confidence']:.2f} @ {r['bbox']}")

        if args.save and PIL_AVAILABLE:
            img = Image.open(args.image).convert("RGB")
            img = detector.draw_results(img, results)
            img.save(args.save)
            print(f"结果已保存到: {args.save}")

    elif args.screen:
        results = detector.detect_screen(region=region, classes=target_classes)
        print(f"检测到 {len(results)} 个目标:")
        for r in results:
            print(f"  - {r['class']}: {r['confidence']:.2f} @ {r['bbox']}")

        if args.save and PIL_AVAILABLE:
            img = detector._capture_screen(region)
            if img:
                img = detector.draw_results(img, results)
                img.save(args.save)
                print(f"结果已保存到: {args.save}")
