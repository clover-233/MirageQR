import sys
import os
from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout,QFileDialog
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QPixmap
from qfluentwidgets import (
    FluentWindow, NavigationItemPosition, FluentIcon, PushButton, TextEdit, ImageLabel,
    CardWidget, BodyLabel, TitleLabel, SubtitleLabel,
    InfoBar, InfoBarPosition, Slider, ComboBox, ToolButton,
)
from MyQR import myqr
from PIL import Image, ImageSequence
import numpy as np
import shutil
import subprocess
import platform

class QRGeneratorThread(QThread):
    finished = Signal(str)  
    error = Signal(str) 
    
    def __init__(self, text, save_path, logo_path=None, colorized=True, contrast=1.0, brightness=1.0, gif_mode=False, version=None, level='H'):
        super().__init__()
        self.text = text
        self.save_path = save_path
        self.logo_path = logo_path
        self.colorized = colorized
        self.contrast = contrast
        self.brightness = brightness
        self.gif_mode = gif_mode
        self.version = version
        self.level = level
    
    def run(self):
        try:
            if self.logo_path and os.path.exists(self.logo_path):
                if self.gif_mode:
                    # 构建参数字典
                    params = {
                        'words': self.text,
                        'level': self.level,
                        'picture': self.logo_path,
                        'colorized': self.colorized,
                        'contrast': self.contrast,
                        'brightness': self.brightness,
                        'save_name': os.path.basename(self.save_path).replace('.png', '.gif'),
                        'save_dir': os.path.dirname(self.save_path)
                    }
                    # 只有当version不为None时才添加version参数
                    if self.version is not None:
                        params['version'] = self.version
                    myqr.run(**params)
                    self.save_path = self.save_path.replace('.png', '.gif')
                    self._fix_gif_loop(self.save_path)
                    # GIF也需要裁剪白边
                    self._trim_white_border_gif(self.save_path)
                else:
                    # 构建参数字典
                    params = {
                        'words': self.text,
                        'level': self.level,
                        'picture': self.logo_path,
                        'colorized': self.colorized,
                        'contrast': self.contrast,
                        'brightness': self.brightness,
                        'save_name': os.path.basename(self.save_path),
                        'save_dir': os.path.dirname(self.save_path)
                    }
                    # 只有当version不为None时才添加version参数
                    if self.version is not None:
                        params['version'] = self.version
                    myqr.run(**params)
                    # 裁剪白边
                    self._trim_white_border(self.save_path)
            else:
                # 无背景模式
                save_name = os.path.basename(self.save_path)
                if self.gif_mode:
                    save_name = save_name.replace('.png', '.gif')
                    self.save_path = self.save_path.replace('.png', '.gif')
                
                # 构建参数字典
                params = {
                    'words': self.text,
                    'level': self.level,
                    'save_name': save_name,
                    'save_dir': os.path.dirname(self.save_path)
                }
                # 只有当version不为None时才添加version参数
                if self.version is not None:
                    params['version'] = self.version
                myqr.run(**params)
                
                # 如果是gif模式，修复循环设置
                if self.gif_mode:
                    self._fix_gif_loop(self.save_path)
                    self._trim_white_border_gif(self.save_path)
                else:
                    self._trim_white_border(self.save_path)
            
            self.finished.emit(self.save_path)
        except Exception as e:
            self.error.emit(str(e))
    

    def _fix_gif_loop(self, gif_path):
        try:
            if not gif_path.lower().endswith('.gif'):
                return
            
            
            with Image.open(gif_path) as img:
                if hasattr(img, 'info') and img.info.get('loop', 1) == 0:
                    return 
                
                frames = []
                durations = []
                
                for frame in ImageSequence.Iterator(img):
                    frames.append(frame.copy())
                    original_duration = frame.info.get('duration')
                    if original_duration is None or original_duration <= 0:
                        original_duration = 50
                    durations.append(original_duration)
                
                if frames:
                    frames[0].save(
                        gif_path,
                        save_all=True,
                        append_images=frames[1:],
                        duration=durations,
                        loop=0, 
                        optimize=False,
                        disposal=2
                    )
        except Exception as e:
            print(f"修复GIF循环失败: {e}")
    
    def _trim_white_border(self, image_path):
        # 裁剪图片的白边
        try:

            
            with Image.open(image_path) as img:
                if img.mode != 'RGB':
                    img = img.convert('RGB')
                
                img_array = np.array(img)
                
                # 计算每个像素的灰度值（用于检测白色区域）
                gray = np.mean(img_array, axis=2)
                
                # 找到非白像素
                non_white_pixels = gray < 250
                
                # 包含非白像素的行和列
                rows = np.any(non_white_pixels, axis=1)
                cols = np.any(non_white_pixels, axis=0)
                
                # 找到边界
                if np.any(rows) and np.any(cols):
                    top = np.argmax(rows)
                    bottom = len(rows) - np.argmax(rows[::-1]) - 1
                    left = np.argmax(cols)
                    right = len(cols) - np.argmax(cols[::-1]) - 1
                    
                    # # 添加少量边距
                    # margin = 0
                    # top = max(0, top - margin)
                    # left = max(0, left - margin)
                    # bottom = min(img.height - 1, bottom + margin)
                    # right = min(img.width - 1, right + margin)
                    
                    # 显示裁剪信息
                    original_size = f"{img.width}x{img.height}"
                    new_size = f"{right - left + 1}x{bottom - top + 1}"
                    print(f"裁剪白边: {original_size} -> {new_size}, 边界: ({left},{top},{right},{bottom})")
                    
                    # 裁剪图片
                    cropped_img = img.crop((left, top, right + 1, bottom + 1))
                    cropped_img.save(image_path)
                else:
                    print("未检测到需要裁剪的白边")
                    
        except Exception as e:
            # 如果裁剪失败，不影响主要功能
            print(f"裁剪白边失败: {e}")
    
    def _trim_white_border_gif(self, gif_path):
        # 裁剪GIF文件的白边
        try:
            
            with Image.open(gif_path) as gif:
                frames = []
                durations = []
                
                # 分析第一帧来确定裁剪区域
                first_frame = gif.convert('RGB')
                img_array = np.array(first_frame)
                gray = np.mean(img_array, axis=2)
                non_white_pixels = gray < 250
                
                rows = np.any(non_white_pixels, axis=1)
                cols = np.any(non_white_pixels, axis=0)
                
                if np.any(rows) and np.any(cols):
                    top = np.argmax(rows)
                    bottom = len(rows) - np.argmax(rows[::-1]) - 1
                    left = np.argmax(cols)
                    right = len(cols) - np.argmax(cols[::-1]) - 1
                    
                    # # 添加少量边距
                    # margin = 2
                    # top = max(0, top - margin)
                    # left = max(0, left - margin)
                    # bottom = min(gif.height - 1, bottom + margin)
                    # right = min(gif.width - 1, right + margin)
                    
                    # 显示裁剪信息
                    original_size = f"{gif.width}x{gif.height}"
                    new_size = f"{right - left + 1}x{bottom - top + 1}"
                    print(f"裁剪GIF白边: {original_size} -> {new_size}, 边界: ({left},{top},{right},{bottom})")
                    
                    # 处理所有帧
                    for frame_num in range(gif.n_frames):
                        gif.seek(frame_num)
                        frame = gif.copy()
                        
                        # 裁剪当前帧
                        cropped_frame = frame.crop((left, top, right + 1, bottom + 1))
                        frames.append(cropped_frame)
                        
                        # 获取帧持续时间
                        duration = gif.info.get('duration', 100)
                        durations.append(duration)
                    
                    # 保存裁剪后的GIF
                    if frames:
                        frames[0].save(
                            gif_path,
                            save_all=True,
                            append_images=frames[1:],
                            duration=durations,
                            loop=0
                        )
                else:
                    print("GIF未检测到需要裁剪的白边")
                    
        except Exception as e:
            # 如果裁剪失败，不影响主要功能
            print(f"裁剪GIF白边失败: {e}")


class QRGeneratorWidget(QWidget):
    
    def __init__(self):
        super().__init__()
        self.logo_path = None
        self.current_qr_path = None
        self.init_ui()
    
    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        layout.setContentsMargins(30, 30, 30, 30)
        
        # 标题
        title = TitleLabel("MirageQR - 二维码生成器")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        
        # 输入区域
        input_card = CardWidget()
        input_layout = QVBoxLayout(input_card)
        
        # 文本输入
        text_label = SubtitleLabel("输入要生成二维码的内容:")
        input_layout.addWidget(text_label)
        
        # 中文警告提示
        warning_label = BodyLabel("⚠️ 注意：myqr库不支持中文内容，请使用英文或数字")
        warning_label.setStyleSheet("color: #ff6b6b; font-weight: bold;")
        input_layout.addWidget(warning_label)
        
        self.text_input = TextEdit()
        self.text_input.setAcceptRichText(False)
        self.text_input.setPlaceholderText("请输入文本、网址或其他内容（仅支持英文和数字）...")
        self.text_input.setMaximumHeight(120)
        input_layout.addWidget(self.text_input)
        
        # Logo选择
        logo_layout = QHBoxLayout()
        logo_label = BodyLabel("选择背景图片 (可选):")
        logo_layout.addWidget(logo_label)
        
        self.logo_button = PushButton("选择图片")
        self.logo_button.setIcon(FluentIcon.PHOTO)
        self.logo_button.clicked.connect(self.select_logo)
        logo_layout.addWidget(self.logo_button)
        
        self.logo_status = BodyLabel("未选择")
        self.logo_status.setStyleSheet("color: gray;")
        logo_layout.addWidget(self.logo_status)
        
        logo_layout.addStretch()
        input_layout.addLayout(logo_layout)
        
        # 高级设置
        settings_label = SubtitleLabel("高级设置:")
        input_layout.addWidget(settings_label)
        
        # 二维码版本设置
        version_layout = QHBoxLayout()
        
        # 添加信息图标
        version_info_btn = ToolButton()
        version_info_btn.setIcon(FluentIcon.INFO)
        version_info_btn.setFixedSize(20, 20)
        version_info_btn.setToolTip("二维码版本说明\n\n• 版本决定二维码的大小和数据容量\n• 版本1：21×21模块，约25个字符\n• 版本15：77×77模块，约1,852个字符\n• 自动模式会根据内容选择最小版本\n• 版本越高二维码越大，处理速度越慢")
        version_layout.addWidget(version_info_btn)
        
        version_layout.addWidget(BodyLabel("二维码版本:"))
        self.version_combo = ComboBox()
        self.version_combo.addItems(["自动"] + [str(i) for i in range(1, 16)])
        self.version_combo.setCurrentIndex(0)
        self.version_combo.setToolTip("控制二维码大小和数据容量\n• 自动：根据内容自动选择最小版本\n• 版本1：21×21模块，约25个字符\n• 版本15：77×77模块，约1,852个字符\n• 版本越高二维码越大，但处理速度越慢")
        version_layout.addWidget(self.version_combo)
        version_layout.addStretch()
        input_layout.addLayout(version_layout)
        
        # 错误纠正级别设置
        level_layout = QHBoxLayout()
        
        # 添加信息图标
        level_info_btn = ToolButton()
        level_info_btn.setIcon(FluentIcon.INFO)
        level_info_btn.setFixedSize(20, 20)
        level_info_btn.setToolTip("错误纠正级别说明\n\n• 控制二维码的容错能力和扫描可靠性\n• L级：约7%容错，适合清洁环境\n• M级：约15%容错，一般印刷品\n• Q级：约25%容错，户外使用\n• H级：约30%容错，最高可靠性和清晰度\n• 级别越高，二维码越复杂但越可靠")
        level_layout.addWidget(level_info_btn)
        
        level_layout.addWidget(BodyLabel("错误纠正级别:"))
        self.level_combo = ComboBox()
        self.level_combo.addItems(["L (低)", "M (中)", "Q (较高)", "H (高)"])
        self.level_combo.setCurrentIndex(3)  # 默认选择H级别
        self.level_combo.setToolTip("控制二维码的容错能力\n• L级：约7%容错，适合清洁环境\n• M级：约15%容错，一般印刷品\n• Q级：约25%容错，户外使用\n• H级：约30%容错，最高可靠性和清晰度")
        level_layout.addWidget(self.level_combo)
        level_layout.addStretch()
        input_layout.addLayout(level_layout)
        
        # 彩色化选项
        color_layout = QHBoxLayout()
        color_layout.addWidget(BodyLabel("彩色化:"))
        self.colorized_combo = ComboBox()
        self.colorized_combo.addItems(["否", "是"])
        self.colorized_combo.setCurrentIndex(1)
        self.colorized_combo.setToolTip("控制二维码是否使用背景图片的颜色\n• 否：生成黑白二维码，忽略背景图颜色\n• 是：生成彩色二维码，保留背景图颜色\n• 注意：彩色模式需要背景图片支持")
        color_layout.addWidget(self.colorized_combo)
        color_layout.addStretch()
        input_layout.addLayout(color_layout)
        
        # 对比度设置
        contrast_layout = QHBoxLayout()
        contrast_layout.addWidget(BodyLabel("对比度:"))
        self.contrast_slider = Slider(Qt.Horizontal)
        self.contrast_slider.setRange(50, 200)
        self.contrast_slider.setValue(100)
        self.contrast_slider.valueChanged.connect(self.update_contrast_label)
        self.contrast_slider.setToolTip("调节二维码的对比度\n• 范围：0.5 - 2.0\n• 默认：1.0（原始对比度）\n• 提高对比度可增强二维码清晰度\n• 过高可能导致细节丢失")
        contrast_layout.addWidget(self.contrast_slider)
        self.contrast_label = BodyLabel("1.0")
        contrast_layout.addWidget(self.contrast_label)
        input_layout.addLayout(contrast_layout)
        
        # 亮度设置
        brightness_layout = QHBoxLayout()
        brightness_layout.addWidget(BodyLabel("亮度:"))
        self.brightness_slider = Slider(Qt.Horizontal)
        self.brightness_slider.setRange(50, 200)
        self.brightness_slider.setValue(100)
        self.brightness_slider.valueChanged.connect(self.update_brightness_label)
        self.brightness_slider.setToolTip("调节二维码的亮度\n• 范围：0.5 - 2.0\n• 默认：1.0（原始亮度）\n• 适当调节可改善扫描效果\n• 建议配合对比度一起调节")
        brightness_layout.addWidget(self.brightness_slider)
        self.brightness_label = BodyLabel("1.0")
        brightness_layout.addWidget(self.brightness_label)
        input_layout.addLayout(brightness_layout)
        
        layout.addWidget(input_card)
        
        # 按钮区域
        button_layout = QHBoxLayout()
        
        self.generate_button = PushButton("生成二维码")
        self.generate_button.setIcon(FluentIcon.QRCODE)
        self.generate_button.clicked.connect(self.generate_qr)
        button_layout.addWidget(self.generate_button)
        
        self.save_button = PushButton("保存二维码")
        self.save_button.setIcon(FluentIcon.SAVE)
        self.save_button.clicked.connect(self.save_qr)
        self.save_button.setEnabled(False)
        button_layout.addWidget(self.save_button)
        
        button_layout.addStretch()
        layout.addLayout(button_layout)
        
        # 二维码显示区域
        display_card = CardWidget()
        display_layout = QVBoxLayout(display_card)
        
        display_title = SubtitleLabel("生成的二维码:")
        display_layout.addWidget(display_title)
        
        self.qr_display = ImageLabel()
        self.qr_display.setFixedSize(300, 300)
        self.qr_display.setAlignment(Qt.AlignCenter)
        self.qr_display.setStyleSheet("""
            ImageLabel {
                border: 2px dashed #ccc;
                border-radius: 8px;
                background-color: #f9f9f9;
            }
        """)
        self.qr_display.setScaledContents(True)  # 允许内容缩放
        display_layout.addWidget(self.qr_display, alignment=Qt.AlignCenter)
        
        # 预览按钮
        self.preview_button = PushButton("预览二维码")
        self.preview_button.setIcon(FluentIcon.VIEW)
        self.preview_button.clicked.connect(self.preview_qr)
        self.preview_button.setEnabled(False)
        display_layout.addWidget(self.preview_button, alignment=Qt.AlignCenter)
        
        layout.addWidget(display_card)
        layout.addStretch()
    
    def update_contrast_label(self, value):
        # 更新对比度标签
        contrast = value / 100.0
        self.contrast_label.setText(f"{contrast:.1f}")
    
    def update_brightness_label(self, value):
        # 更新亮度标签
        brightness = value / 100.0
        self.brightness_label.setText(f"{brightness:.1f}")
    
    def select_logo(self):
        # 选择图片
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择图片",
            "",
            "图片文件 (*.png *.jpg *.jpeg *.bmp *.gif);;动图文件 (*.gif);;静态图片 (*.png *.jpg *.jpeg *.bmp)"
        )
        
        if file_path:
            self.logo_path = file_path
            self.logo_status.setText(f"已选择: {os.path.basename(file_path)}")
            self.logo_status.setStyleSheet("color: green;")
            

        else:
            self.logo_path = None
            self.logo_status.setText("未选择")
            self.logo_status.setStyleSheet("color: gray;")
    
    def generate_qr(self):
        # 生成二维码
        text = self.text_input.toPlainText().strip()
        if not text:
            InfoBar.warning(
                title="警告",
                content="请输入要生成二维码的内容",
                orient=Qt.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self
            )
            return
        
        # 禁用生成按钮
        self.generate_button.setEnabled(False)
        self.generate_button.setText("生成中...")
        
        # 设置保存路径
        temp_dir = os.path.join(os.getcwd(), "temp")
        os.makedirs(temp_dir, exist_ok=True)
        save_path = os.path.join(temp_dir, "qrcode.png")
        
        # 获取设置
        colorized = self.colorized_combo.currentText() == "是"
        gif_mode = self.logo_path and self.logo_path.lower().endswith('.gif')
        contrast = self.contrast_slider.value() / 100.0
        brightness = self.brightness_slider.value() / 100.0
        
        # 获取版本和错误纠正级别
        version_text = self.version_combo.currentText()
        version = None if version_text == "自动" else int(version_text)
        level_text = self.level_combo.currentText()
        level = level_text.split(' ')[0]  # 提取L、M、Q、H
        
        # 创建生成线程
        self.qr_thread = QRGeneratorThread(
            text=text,
            save_path=save_path,
            logo_path=self.logo_path,
            colorized=colorized,
            contrast=contrast,
            brightness=brightness,
            gif_mode=gif_mode,
            version=version,
            level=level
        )
        self.qr_thread.finished.connect(self.on_qr_generated)
        self.qr_thread.error.connect(self.on_qr_error)
        self.qr_thread.start()
    
    def on_qr_generated(self, qr_path):
        # 二维码生成完成
        self.current_qr_path = qr_path
        
        # 显示二维码
        pixmap = QPixmap(qr_path)
        scaled_pixmap = pixmap.scaled(
            self.qr_display.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation
        )
        self.qr_display.setPixmap(scaled_pixmap)
        
        # 恢复按钮状态
        self.generate_button.setEnabled(True)
        self.generate_button.setText("生成二维码")
        self.save_button.setEnabled(True)
        self.preview_button.setEnabled(True)
        
        # 显示成功信息
        InfoBar.success(
            title="成功",
            content="二维码生成成功！",
            orient=Qt.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP,
            duration=3000,
            parent=self
        )
    
    def on_qr_error(self, error_msg):
        # 二维码生成错误
        # 恢复按钮状态
        self.generate_button.setEnabled(True)
        self.generate_button.setText("生成二维码")
        
        # 显示错误信息
        InfoBar.error(
            title="错误",
            content=f"生成二维码失败: {error_msg}",
            orient=Qt.Horizontal,
            isClosable=True,
            position=InfoBarPosition.TOP,
            duration=5000,
            parent=self
        )
    

    
    def save_qr(self):
        # 保存二维码
        if not self.current_qr_path or not os.path.exists(self.current_qr_path):
            InfoBar.warning(
                title="警告",
                content="没有可保存的二维码",
                orient=Qt.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self
            )
            return
        
        # 根据当前二维码类型设置默认文件名和过滤器
        if self.current_qr_path and self.current_qr_path.endswith('.gif'):
            default_name = "qrcode.gif"
            file_filter = "GIF文件 (*.gif);;PNG文件 (*.png);;JPEG文件 (*.jpg);;所有文件 (*)"
        else:
            default_name = "qrcode.png"
            file_filter = "PNG文件 (*.png);;JPEG文件 (*.jpg);;GIF文件 (*.gif);;所有文件 (*)"
        
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "保存二维码",
            default_name,
            file_filter
        )
        
        if file_path:
            try:
                # 复制文件

                shutil.copy2(self.current_qr_path, file_path)
                
                InfoBar.success(
                    title="成功",
                    content=f"二维码已保存到: {file_path}",
                    orient=Qt.Horizontal,
                    isClosable=True,
                    position=InfoBarPosition.TOP,
                    duration=3000,
                    parent=self
                )
            except Exception as e:
                InfoBar.error(
                    title="错误",
                    content=f"保存失败: {str(e)}",
                    orient=Qt.Horizontal,
                    isClosable=True,
                    position=InfoBarPosition.TOP,
                    duration=5000,
                    parent=self
                )
    
    def preview_qr(self):
        # 预览二维码
        if not self.current_qr_path or not os.path.exists(self.current_qr_path):
            InfoBar.warning(
                title="警告",
                content="没有可预览的二维码",
                orient=Qt.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=3000,
                parent=self
            )
            return
        
        try:    
            system = platform.system()
            if system == "Windows":
                os.startfile(self.current_qr_path)
            elif system == "Darwin":  # macOS
                subprocess.run(["open", self.current_qr_path])
            else:  # Linux
                subprocess.run(["xdg-open", self.current_qr_path])
                
            InfoBar.success(
                title="成功",
                content="已在默认程序中打开二维码",
                orient=Qt.Horizontal,
                isClosable=True,
                position=InfoBarPosition.TOP,
                duration=2000,
                parent=self
            )
        except Exception as e:
             InfoBar.error(
                 title="错误",
                 content=f"预览失败: {str(e)}",
                 orient=Qt.Horizontal,
                 isClosable=True,
                 position=InfoBarPosition.TOP,
                 duration=5000,
                 parent=self
             )


class MainWindow(FluentWindow):
    # 主窗口
    
    def __init__(self):
        super().__init__()
        self.init_window()
        self.init_navigation()
    
    def init_window(self):
        # 初始化窗口
        self.setWindowTitle("MirageQR - 二维码生成器")
        self.resize(800, 900)
        
        # 设置窗口图标
        self.setWindowIcon(FluentIcon.QRCODE.icon())
    
    def init_navigation(self):
        # 初始化导航
        # 添加二维码生成器页面
        self.qr_generator = QRGeneratorWidget()
        self.qr_generator.setObjectName("qr_generator")
        self.addSubInterface(
            self.qr_generator,
            FluentIcon.QRCODE,
            "二维码生成器",
            NavigationItemPosition.TOP
        )
        
        # 设置默认页面
        self.stackedWidget.setCurrentWidget(self.qr_generator)


def main():
    # 主函数
    app = QApplication(sys.argv)
    
    # 设置应用程序信息
    app.setApplicationName("MirageQR")
    app.setApplicationVersion("1.0.0")
    app.setOrganizationName("MirageQR")
    
    # 创建主窗口
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()