import sys
import json
import os
import math
import random
from PyQt6.QtWidgets import (QApplication, QMainWindow, QGraphicsView, QGraphicsScene, 
                             QGraphicsEllipseItem, QGraphicsLineItem, QVBoxLayout, 
                             QWidget, QPushButton, QLineEdit, QHBoxLayout, QInputDialog, QMessageBox)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QBrush, QColor, QPen, QFont

class GoalNode:
    def __init__(self, text, id_count, parent=None):
        self.id = id_count
        self.text = text
        self.parent = parent
        self.subgoals = []
        self.base_x = 0.0  
        self.base_y = 0.0
        self.anim_offset_x = 0.0 
        self.anim_offset_y = 0.0
        self.phase = random.uniform(0, 100) 

    def to_dict(self):
        return {
            "id": self.id,
            "text": self.text,
            "subgoals": [child.to_dict() for child in self.subgoals]
        }

    @staticmethod
    def from_dict(data, id_generator, parent=None):
        node = GoalNode(data["text"], data["id"], parent)
        if data["id"] >= id_generator:
            id_generator = data["id"] + 1
        for child_data in data.get("subgoals", []):
            node.subgoals.append(GoalNode.from_dict(child_data, id_generator, node))
        return node

class InteractiveDot(QGraphicsEllipseItem):
    def __init__(self, radius, node, app):
        super().__init__(-radius, -radius, radius * 2, radius * 2)
        self.node = node
        self.app = app
        self.radius = radius
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        
        self.setBrush(QBrush(QColor("#ffffff")))
        self.update_stroke()

    def update_stroke(self):
        if self.node == self.app.selected_node:
            self.setPen(QPen(QColor("#00ff00"), 3)) 
        else:
            self.setPen(QPen(QColor("#ffffff"), 1))

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.app.select_node(self.node)
        elif event.button() == Qt.MouseButton.RightButton:
            if self.node.parent is None:
                QMessageBox.warning(self.app, "Ошибка", "Нельзя удалить главную цель!")
                return
            reply = QMessageBox.question(self.app, "Удаление", f"Удалить цель '{self.node.text}' и все её подцели?",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                self.node.parent.subgoals.remove(self.node)
                if self.app.selected_node == self.node:
                    self.app.select_node(self.app.root_node)
                self.app.refresh_structure()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            new_text, ok = QInputDialog.getText(self.app, "Редактирование", "Введите новое название цели:", text=self.node.text)
            if ok and new_text.strip():
                self.node.text = new_text.strip()
                self.app.refresh_structure()

class TreeTaskManager(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Карта Целей (Круговая)")
        self.resize(1100, 750)
        self.setStyleSheet("background-color: #000000; color: #ffffff;")

        self.id_counter = 0
        self.docs_dir = os.path.expanduser("~/Documents")
        self.db_filename = os.path.join(self.docs_dir, "my_goals_tree.json")
        
        self.load_tree()
        self.selected_node = self.root_node

        self.scene = QGraphicsScene()
        self.view = QGraphicsView(self.scene)
        self.view.setRenderHint(self.view.renderHints().Antialiasing)
        self.view.setStyleSheet("border: none; background-color: #000000;")
        self.view.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)

        # Интерфейс
        self.info_label = QLineEdit()
        self.info_label.setReadOnly(True)
        self.info_label.setStyleSheet("border: none; background: transparent; color: #888888; font-size: 13px;")
        
        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("Напишите название подцели и нажмите Enter...")
        self.input_field.setStyleSheet("padding: 10px; border: 1px solid #333333; border-radius: 4px; background-color: #111111; color: white; font-size: 13px;")
        
        self.add_btn = QPushButton("Добавить подцель")
        self.add_btn.setStyleSheet("padding: 10px 20px; background-color: #ffffff; color: black; border: none; border-radius: 4px; font-weight: bold;")
        
        self.add_btn.clicked.connect(self.add_child_goal)
        self.input_field.returnPressed.connect(self.add_child_goal)

        top_layout = QHBoxLayout()
        top_layout.addWidget(self.info_label)
        
        input_layout = QHBoxLayout()
        input_layout.addWidget(self.input_field)
        input_layout.addWidget(self.add_btn)

        main_layout = QVBoxLayout()
        main_layout.addLayout(top_layout)
        main_layout.addWidget(self.view)
        main_layout.addLayout(input_layout)

        container = QWidget()
        container.setLayout(main_layout)
        self.setCentralWidget(container)

        self.visual_nodes = []
        self.visual_edges = []
        self.time_counter = 0.0

        self.select_node(self.root_node)
        self.refresh_structure()

        self.animation_timer = QTimer()
        self.animation_timer.timeout.connect(self.update_animation)
        self.animation_timer.start(16) 

    def select_node(self, node):
        self.selected_node = node
        self.info_label.setText(f"Добавление от узла: {node.text}  |  (2х ЛКМ — переименовать, ПКМ — удалить)")
        for dot, text_item in self.visual_nodes:
            dot.update_stroke()
            text_item.setDefaultTextColor(QColor("#ffffff" if dot.node == self.selected_node else "#aaaaaa"))

    def add_child_goal(self):
        text = self.input_field.text().strip()
        if text:
            new_node = GoalNode(text, self.id_counter, parent=self.selected_node)
            self.id_counter += 1
            self.selected_node.subgoals.append(new_node)
            self.input_field.clear()
            self.refresh_structure()
            self.select_node(new_node) 

    def refresh_structure(self):
        self.scene.clear()
        self.visual_nodes.clear()
        self.visual_edges.clear()
        
        # Задаем координаты центра
        self.root_node.base_x = 0.0
        self.root_node.base_y = 0.0
        
        # Запускаем круговой расчет позиций: первый уровень расходится от 0 до 360 градусов
        self.calculate_circular_positions(self.root_node, start_angle=0.0, end_angle=2*math.pi, distance=180.0)
        
        self.create_graphics_items(self.root_node)
        self.update_positions_on_scene()
        self.save_tree()

    def calculate_circular_positions(self, node, start_angle, end_angle, distance):
        """ Равномерно распределяет подцели по секторам вокруг родительского узла """
        num_children = len(node.subgoals)
        if num_children == 0:
            return

        # Если это первый уровень, распределяем по всему кругу. Если глубокий — выделяем сектор веера
        if node.parent is None:
            angle_step = (end_angle - start_angle) / num_children
            for i, child in enumerate(node.subgoals):
                current_angle = start_angle + i * angle_step
                child.base_x = node.base_x + distance * math.cos(current_angle)
                child.base_y = node.base_y + distance * math.sin(current_angle)
                
                # Для внуков сужаем сектор веера (на 90 градусов), чтобы ветки не пересекались
                self.calculate_circular_positions(child, current_angle - math.pi/4, current_angle + math.pi/4, distance * 0.65)
        else:
            angle_range = end_angle - start_angle
            angle_step = angle_range / max(1, num_children - 1) if num_children > 1 else 0
            
            for i, child in enumerate(node.subgoals):
                if num_children > 1:
                    current_angle = start_angle + i * angle_step
                else:
                    current_angle = start_angle + angle_range / 2.0 # По центру сектора
                    
                child.base_x = node.base_x + distance * math.cos(current_angle)
                child.base_y = node.base_y + distance * math.sin(current_angle)
                
                self.calculate_circular_positions(child, current_angle - math.pi/6, current_angle + math.pi/6, distance * 0.8)

    def create_graphics_items(self, node):
        for child in node.subgoals:
            line = QGraphicsLineItem()
            line.setPen(QPen(QColor("#555555"), 1.5))
            line.setZValue(-1)
            self.scene.addItem(line)
            self.visual_edges.append((line, node, child))
            self.create_graphics_items(child)

        radius = 8 if node.parent is None else 5
        dot = InteractiveDot(radius, node, self)
        self.scene.addItem(dot)

        text_item = self.scene.addText(node.text)
        text_item.setDefaultTextColor(QColor("#ffffff" if node == self.selected_node else "#aaaaaa"))
        
        font_size = 11 if node.parent is None else 10
        text_item.setFont(QFont("Segoe UI", font_size, QFont.Weight.Bold if node.parent is None else QFont.Weight.Normal))
        
        self.visual_nodes.append((dot, text_item))

    def update_animation(self):
        self.time_counter += 0.025
        
        def animate_node(node):
            amp_x = 5.0 if node.parent else 2.5
            amp_y = 4.0 if node.parent else 2.0
            
            node.anim_offset_x = math.sin(self.time_counter + node.phase) * amp_x
            node.anim_offset_y = math.cos(self.time_counter * 0.8 + node.phase) * amp_y
            
            for child in node.subgoals:
                animate_node(child)

        animate_node(self.root_node)
        self.update_positions_on_scene()

    def update_positions_on_scene(self):
        for dot, text_item in self.visual_nodes:
            node = dot.node
            x = node.base_x + node.anim_offset_x
            y = node.base_y + node.anim_offset_y
            dot.setPos(x, y)
            text_item.setPos(x - text_item.boundingRect().width() / 2, y + dot.radius + 3)

        for line, parent_node, child_node in self.visual_edges:
            px = parent_node.base_x + parent_node.anim_offset_x
            py = parent_node.base_y + parent_node.anim_offset_y
            cx = child_node.base_x + child_node.anim_offset_x
            cy = child_node.base_y + child_node.anim_offset_y
            line.setLine(px, py, cx, cy)

    def save_tree(self):
        try:
            with open(self.db_filename, "w", encoding="utf-8") as f:
                json.dump(self.root_node.to_dict(), f, ensure_ascii=False, indent=4)
        except Exception:
            pass

    def load_tree(self):
        if os.path.exists(self.db_filename):
            try:
                with open(self.db_filename, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.root_node = GoalNode.from_dict(data, self.id_counter)
                return
            except Exception:
                pass
        self.root_node = GoalNode("Заработать миллион", 0)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = TreeTaskManager()
    window.show()
    sys.exit(app.exec())

