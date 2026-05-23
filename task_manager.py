import sys
import json
import os
import math
import random
from PyQt6.QtWidgets import (QApplication, QMainWindow, QGraphicsView, QGraphicsScene, 
                             QGraphicsEllipseItem, QGraphicsPathItem, QGraphicsRectItem, QVBoxLayout, 
                             QWidget, QPushButton, QLineEdit, QHBoxLayout, QInputDialog, QMessageBox,
                             QGraphicsDropShadowEffect, QMenu)
from PyQt6.QtCore import Qt, QTimer, QElapsedTimer, QPointF
from PyQt6.QtGui import QBrush, QColor, QPen, QFont, QPainterPath, QLinearGradient, QRadialGradient, QPainter

# --------------------------------------------
# Черно-белая цветовая схема
# --------------------------------------------
COLOR_BG = QColor(0, 0, 0)
COLOR_NODE_BASE = QColor(255, 255, 255)
COLOR_NODE_SELECTED = QColor(200, 200, 200)
COLOR_NODE_HOVER = QColor(220, 220, 220)
COLOR_STROKE = QColor(255, 255, 255)
COLOR_STROKE_SELECTED = QColor(200, 200, 200)
COLOR_LINE_DEPTH = [QColor(180, 180, 180), QColor(140, 140, 140), QColor(100, 100, 100), QColor(60, 60, 60)]
COLOR_TEXT = QColor(255, 255, 255)
COLOR_TEXT_SELECTED = QColor(200, 200, 200)
COLOR_PARTICLES = [QColor(255, 255, 255, 80), QColor(200, 200, 200, 60), QColor(150, 150, 150, 50)]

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
        self.pulse_impulse = 0.0  # для эффекта "сознание дерева"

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

class Particle(QGraphicsEllipseItem):
    def __init__(self, x, y, radius, color, speed_x, speed_y):
        super().__init__(-radius, -radius, radius*2, radius*2)
        self.setPos(x, y)
        self.setBrush(QBrush(color))
        self.setPen(QPen(Qt.GlobalColor.transparent))
        self.speed_x = speed_x
        self.speed_y = speed_y
        self.radius = radius

    def update_position(self, bounds_min, bounds_max):
        self.setPos(self.x() + self.speed_x, self.y() + self.speed_y)
        if self.x() < bounds_min:
            self.setX(bounds_max)
        if self.x() > bounds_max:
            self.setX(bounds_min)
        if self.y() < bounds_min:
            self.setY(bounds_max)
        if self.y() > bounds_max:
            self.setY(bounds_min)

class NebulaParticle(QGraphicsEllipseItem):
    """Частица фоновой туманности/галактики"""
    def __init__(self, x, y, radius, brightness, speed, angle, arm_offset):
        super().__init__(-radius, -radius, radius*2, radius*2)
        self.setPos(x, y)
        alpha = int(brightness * 40)
        self.setBrush(QBrush(QColor(255, 255, 255, alpha)))
        self.setPen(QPen(Qt.GlobalColor.transparent))
        self.radius = radius
        self.speed = speed
        self.angle = angle
        self.base_r = math.sqrt(x*x + y*y)
        self.base_angle = math.atan2(y, x)
        self.arm_offset = arm_offset

    def update_nebula(self, dt, time):
        # Вращаем частицу вокруг центра
        self.angle += self.speed * dt * 0.15
        r = self.base_r * (1.0 + math.sin(time * 0.3 + self.arm_offset) * 0.1)
        nx = math.cos(self.angle + self.base_angle) * r
        ny = math.sin(self.angle + self.base_angle) * r
        self.setPos(nx, ny)
        # Мерцание яркости
        flicker = 0.7 + 0.3 * math.sin(time * 1.5 + self.arm_offset * 2)
        alpha = int(40 * flicker)
        self.setBrush(QBrush(QColor(255, 255, 255, alpha)))

class Spark(QGraphicsEllipseItem):
    """Искра для эффекта разряда"""
    def __init__(self, x, y, angle, speed, life):
        super().__init__(-1.5, -1.5, 3, 3)
        self.setPos(x, y)
        self.angle = angle
        self.speed = speed
        self.life = life
        self.max_life = life
        alpha = 200
        self.setBrush(QBrush(QColor(255, 255, 255, alpha)))
        self.setPen(QPen(Qt.GlobalColor.transparent))
        self.setZValue(5)
        self.trail = []

    def update_spark(self, dt):
        self.life -= dt
        # Затухание
        progress = max(0, self.life / self.max_life)
        alpha = int(200 * progress)
        self.setBrush(QBrush(QColor(255, 255, 255, alpha)))
        # Движение с небольшим случайным отклонением
        dx = math.cos(self.angle) * self.speed * dt
        dy = math.sin(self.angle) * self.speed * dt
        dx += random.uniform(-5, 5) * dt
        dy += random.uniform(-5, 5) * dt
        self.setPos(self.x() + dx, self.y() + dy)

    def is_dead(self):
        return self.life <= 0

class RippleRing(QGraphicsEllipseItem):
    """Волна/кольцо, расходящееся от узла"""
    def __init__(self, x, y):
        super().__init__(-2, -2, 4, 4)
        self.setPos(x, y)
        self.center_x = x
        self.center_y = y
        self.radius = 2.0
        self.max_radius = 300.0
        self.life = 1.0
        self.setZValue(10)
        self.setPen(QPen(Qt.GlobalColor.transparent))
        self.update_appearance()

    def update_ring(self, dt):
        self.life -= dt * 0.5
        self.radius += dt * 200.0
        # Обновляем размер
        self.setRect(-self.radius, -self.radius, self.radius*2, self.radius*2)
        self.update_appearance()

    def update_appearance(self):
        progress = min(1.0, self.radius / self.max_radius)
        alpha = int(80 * (1.0 - progress) * self.life)
        width = 2.0 * (1.0 - progress * 0.7)
        self.setPen(QPen(QColor(255, 255, 255, alpha), width))

    def is_finished(self):
        return self.life <= 0 or self.radius >= self.max_radius

class EdgeParticle(QGraphicsEllipseItem):
    """Микро-частица, движущаяся вдоль линии связи"""
    def __init__(self, parent_id, child_id):
        super().__init__(-2, -2, 4, 4)
        self.parent_id = parent_id
        self.child_id = child_id
        self.progress = random.uniform(0, 1)
        self.speed = random.uniform(0.15, 0.35)
        self.setBrush(QBrush(QColor(255, 255, 255, 180)))
        self.setPen(QPen(Qt.GlobalColor.transparent))
        self.setZValue(1)

    def update_particle(self, dt):
        self.progress += self.speed * dt
        if self.progress > 1.0:
            self.progress -= 1.0

    def get_point_on_bezier(self, p1, c1, c2, p2, t):
        t2 = t * t
        t3 = t2 * t
        mt = 1 - t
        mt2 = mt * mt
        mt3 = mt2 * mt
        x = mt3 * p1[0] + 3 * mt2 * t * c1[0] + 3 * mt * t2 * c2[0] + t3 * p2[0]
        y = mt3 * p1[1] + 3 * mt2 * t * c1[1] + 3 * mt * t2 * c2[1] + t3 * p2[1]
        return x, y

    def set_position(self, px, py, cx, cy):
        dx = cx - px
        dy = cy - py
        ctrl1_x = px + dx * 0.3
        ctrl1_y = py
        ctrl2_x = cx - dx * 0.3
        ctrl2_y = cy
        p1 = (px, py)
        c1 = (ctrl1_x, ctrl1_y)
        c2 = (ctrl2_x, ctrl2_y)
        p2 = (cx, cy)
        x, y = self.get_point_on_bezier(p1, c1, c2, p2, self.progress)
        self.setPos(x, y)

class InteractiveDot(QGraphicsEllipseItem):
    def __init__(self, radius, node, app):
        super().__init__(-radius, -radius, radius * 2, radius * 2)
        self.node = node
        self.app = app
        self.radius = radius
        self.base_radius = radius
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.hovered = False
        self.setTransformOriginPoint(0, 0)
        self.update_brush()
        self.update_stroke()

    def update_brush(self):
        if self.hovered:
            grad = QRadialGradient(0, 0, self.base_radius)
            grad.setColorAt(0, QColor(255, 255, 255))
            grad.setColorAt(1, QColor(180, 180, 180))
            self.setBrush(QBrush(grad))
        elif self.node == self.app.selected_node:
            grad = QRadialGradient(0, 0, self.base_radius)
            grad.setColorAt(0, QColor(200, 200, 200))
            grad.setColorAt(1, QColor(100, 100, 100))
            self.setBrush(QBrush(grad))
        else:
            grad = QRadialGradient(0, 0, self.base_radius)
            grad.setColorAt(0, QColor(255, 255, 255))
            grad.setColorAt(1, QColor(150, 150, 150))
            self.setBrush(QBrush(grad))

    def update_stroke(self):
        if self.node == self.app.selected_node:
            self.setPen(QPen(COLOR_STROKE_SELECTED, 2.5)) 
        else:
            self.setPen(QPen(COLOR_STROKE, 1))

    def hoverEnterEvent(self, event):
        self.hovered = True
        self.update_brush()
        self.setScale(1.3)

    def hoverLeaveEvent(self, event):
        self.hovered = False
        self.update_brush()
        self.setScale(1.0)

    def contextMenuEvent(self, event):
        menu = QMenu()
        add_action = menu.addAction("➕ Добавить подцель")
        rename_action = menu.addAction("✏️ Переименовать")
        if self.node.parent is not None:
            delete_action = menu.addAction("🗑️ Удалить")
        else:
            delete_action = None

        action = menu.exec(event.screenPos())
        if action == add_action:
            text, ok = QInputDialog.getText(self.app, "Новая подцель", "Введите название подцели:")
            if ok and text.strip():
                new_node = GoalNode(text.strip(), self.app.id_counter, parent=self.node)
                self.app.id_counter += 1
                self.node.subgoals.append(new_node)
                self.app.refresh_structure()
                self.app.select_node(new_node)
        elif action == rename_action:
            new_text, ok = QInputDialog.getText(self.app, "Редактирование", "Введите новое название цели:", text=self.node.text)
            if ok and new_text.strip():
                self.node.text = new_text.strip()
                self.app.refresh_structure()
        elif action == delete_action:
            reply = QMessageBox.question(self.app, "Удаление", f"Удалить цель '{self.node.text}' и все её подцели?",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                self.node.parent.subgoals.remove(self.node)
                if self.app.selected_node == self.node:
                    self.app.select_node(self.app.root_node)
                self.app.refresh_structure()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.app.select_node(self.node)
            # Эффект 3: Ripple-волна при клике
            self.app.create_ripple(self.node)

class TreeTaskManager(QMainWindow):
    def make_bezier_path(self, x1, y1, x2, y2):
        dx = x2 - x1
        dy = y2 - y1
        ctrl1_x = x1 + dx * 0.3
        ctrl1_y = y1
        ctrl2_x = x2 - dx * 0.3
        ctrl2_y = y2
        path = QPainterPath()
        path.moveTo(x1, y1)
        path.cubicTo(ctrl1_x, ctrl1_y, ctrl2_x, ctrl2_y, x2, y2)
        return path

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

        # Эффект 1: Галактика/Туманность на фоне
        self.nebula_particles = []
        self.init_nebula(300)

        # Статичный фон (сплошной черный — подложка, туманность поверх)
        self.background_item = QGraphicsRectItem(-5000, -5000, 10000, 10000)
        self.background_item.setZValue(-100)
        self.background_item.setBrush(QBrush(QColor(0, 0, 0)))
        self.scene.addItem(self.background_item)

        # Частицы фона
        self.particles = []
        self.particle_timer = QTimer()
        self.particle_timer.timeout.connect(self.update_particles)
        self.particle_timer.start(50)
        self.init_particles(60)

        # Эффект 2: Искры (электрические разряды)
        self.sparks = []

        # Эффект 3: Ripple-волны
        self.ripples = []

        # Интерфейс
        self.info_label = QLineEdit()
        self.info_label.setReadOnly(True)
        self.info_label.setStyleSheet("border: none; background: transparent; color: #888888; font-size: 13px;")

        main_layout = QVBoxLayout()
        main_layout.addWidget(self.info_label)
        main_layout.addWidget(self.view)

        container = QWidget()
        container.setLayout(main_layout)
        self.setCentralWidget(container)

        self.visual_nodes = []    # (dot, text_item, text_width, text_glow)
        self.visual_glows = []    # (glow_item, node)
        self.visual_edges = []    # (path_item, parent_node, child_node, base_color)
        self.edge_particles = []  # (particle, parent_node, child_node)
        self.time_counter = 0.0

        self.select_node(self.root_node)
        self.refresh_structure()

        self.animation_timer = QTimer()
        self.animation_timer.timeout.connect(self.update_animation)
        self.animation_timer.start(1)

        self.elapsed_timer = QElapsedTimer()
        self.elapsed_timer.start()

    def init_nebula(self, count):
        """Создает эффект спиральной галактики"""
        self.nebula_particles.clear()
        arms = 3
        for i in range(count):
            # Спиральная структура
            arm = i % arms
            arm_angle_offset = (arm / arms) * 2 * math.pi
            r = random.uniform(50, 1500)
            angle = r * 0.008 + arm_angle_offset + random.uniform(-0.3, 0.3)
            brightness = random.uniform(0.2, 1.0)
            radius = random.uniform(0.8, 2.5)
            speed = random.uniform(0.5, 1.5)
            
            x = math.cos(angle) * r
            y = math.sin(angle) * r
            
            nebula = NebulaParticle(x, y, radius, brightness, speed, angle, arm_angle_offset)
            nebula.setZValue(-99)
            self.scene.addItem(nebula)
            self.nebula_particles.append(nebula)

    def init_particles(self, count):
        self.particles.clear()
        for _ in range(count):
            x = random.uniform(-1000, 1000)
            y = random.uniform(-1000, 1000)
            radius = random.uniform(1, 3)
            color = random.choice(COLOR_PARTICLES)
            speed_x = random.uniform(-0.5, 0.5)
            speed_y = random.uniform(-0.5, 0.5)
            particle = Particle(x, y, radius, color, speed_x, speed_y)
            particle.setZValue(-99)
            self.scene.addItem(particle)
            self.particles.append(particle)

    def update_particles(self):
        bounds = 2000
        for p in self.particles:
            p.update_position(-bounds, bounds)

    def create_ripple(self, node):
        """Эффект 3: Создает ripple-волну от указанного узла"""
        x = node.base_x + node.anim_offset_x
        y = node.base_y + node.anim_offset_y
        ring = RippleRing(x, y)
        self.scene.addItem(ring)
        self.ripples.append(ring)

    def spawn_sparks(self, px, py, cx, cy, count=5):
        """Эффект 2: Создает искры вдоль линии"""
        for _ in range(count):
            # Рандомная точка на линии
            t = random.uniform(0, 1)
            dx = cx - px
            dy = cy - py
            ctrl1_x = px + dx * 0.3
            ctrl1_y = py
            ctrl2_x = cx - dx * 0.3
            ctrl2_y = cy
            
            # Точка на кривой Безье
            mt = 1 - t
            bx = mt*mt*mt*px + 3*mt*mt*t*ctrl1_x + 3*mt*t*t*ctrl2_x + t*t*t*cx
            by = mt*mt*mt*py + 3*mt*mt*t*ctrl1_y + 3*mt*t*t*ctrl2_y + t*t*t*cy
            
            # Направление от родителя к ребенку
            angle = math.atan2(cy - py, cx - px) + random.uniform(-0.5, 0.5)
            speed = random.uniform(80, 200)
            life = random.uniform(0.3, 0.8)
            
            spark = Spark(bx, by, angle, speed, life)
            self.scene.addItem(spark)
            self.sparks.append(spark)

    def send_tree_impulse(self):
        """Эффект 8: Отправляет импульс от листьев к корню"""
        def find_leaves(node, path):
            if not node.subgoals:
                return [(node, list(path))]
            result = []
            for child in node.subgoals:
                result.extend(find_leaves(child, path + [node]))
            return result
        
        leaves = find_leaves(self.root_node, [])
        if leaves:
            leaf, path_to_root = random.choice(leaves)
            leaf.pulse_impulse = 1.0
            for ancestor in path_to_root:
                ancestor.pulse_impulse = 1.0

    def select_node(self, node):
        self.selected_node = node
        self.info_label.setText(f"Добавление от узла: {node.text}  |  (ПКМ — контекстное меню)")
        for dot, text_item, _, text_glow in self.visual_nodes:
            dot.update_stroke()
            dot.update_brush()
            if dot.node == self.selected_node:
                text_item.setDefaultTextColor(COLOR_TEXT_SELECTED)
                text_glow.setVisible(True)
            else:
                text_item.setDefaultTextColor(COLOR_TEXT)
                text_glow.setVisible(False)

    def refresh_structure(self):
        for dot, text_item, _, text_glow in self.visual_nodes:
            self.scene.removeItem(dot)
            self.scene.removeItem(text_item)
            self.scene.removeItem(text_glow)
        for glow_item, _ in self.visual_glows:
            self.scene.removeItem(glow_item)
        for path_item, _, _, _ in self.visual_edges:
            self.scene.removeItem(path_item)
        for particle, _, _ in self.edge_particles:
            self.scene.removeItem(particle)
        
        self.visual_nodes.clear()
        self.visual_glows.clear()
        self.visual_edges.clear()
        self.edge_particles.clear()
        
        self.root_node.base_x = 0.0
        self.root_node.base_y = 0.0
        
        self.calculate_circular_positions(self.root_node, start_angle=0.0, end_angle=2*math.pi, distance=180.0)
        self.create_graphics_items(self.root_node, depth=0)
        self.update_positions_on_scene()
        self.save_tree()

    def calculate_circular_positions(self, node, start_angle, end_angle, distance):
        num_children = len(node.subgoals)
        if num_children == 0:
            return

        if node.parent is None:
            angle_step = (end_angle - start_angle) / num_children
            for i, child in enumerate(node.subgoals):
                current_angle = start_angle + i * angle_step
                child.base_x = node.base_x + distance * math.cos(current_angle)
                child.base_y = node.base_y + distance * math.sin(current_angle)
                self.calculate_circular_positions(child, current_angle - math.pi/4, current_angle + math.pi/4, distance * 0.65)
        else:
            angle_range = end_angle - start_angle
            angle_step = angle_range / max(1, num_children - 1) if num_children > 1 else 0
            for i, child in enumerate(node.subgoals):
                if num_children > 1:
                    current_angle = start_angle + i * angle_step
                else:
                    current_angle = start_angle + angle_range / 2.0
                child.base_x = node.base_x + distance * math.cos(current_angle)
                child.base_y = node.base_y + distance * math.sin(current_angle)
                self.calculate_circular_positions(child, current_angle - math.pi/6, current_angle + math.pi/6, distance * 0.8)

    def create_graphics_items(self, node, depth=0):
        for child in node.subgoals:
            idx = min(depth, len(COLOR_LINE_DEPTH)-1)
            color = COLOR_LINE_DEPTH[idx]
            path_item = QGraphicsPathItem()
            path_item.setPen(QPen(color, 1.5))
            path_item.setZValue(-1)
            self.scene.addItem(path_item)
            self.visual_edges.append((path_item, node, child, color))

            for _ in range(2):
                particle = EdgeParticle(id(node), id(child))
                particle.setZValue(1)
                self.scene.addItem(particle)
                self.edge_particles.append((particle, node, child))

            self.create_graphics_items(child, depth+1)

        num_sub = len(node.subgoals)
        base_radius = 5 + min(7, num_sub // 3)
        if node.parent is None:
            base_radius = max(base_radius, 10)
        radius = max(3.5, base_radius - depth * 1.2)

        glow_radius = radius * 3.0
        glow = QGraphicsEllipseItem(-glow_radius, -glow_radius, glow_radius * 2, glow_radius * 2)
        glow_alpha = max(5, 25 - depth * 4)
        glow.setBrush(QBrush(QColor(255, 255, 255, glow_alpha)))
        glow.setPen(QPen(Qt.GlobalColor.transparent))
        glow.setZValue(-2)
        self.scene.addItem(glow)
        self.visual_glows.append((glow, node))

        dot = InteractiveDot(radius, node, self)
        self.scene.addItem(dot)

        text_item = self.scene.addText(node.text)
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(4)
        shadow.setOffset(1, 1)
        shadow.setColor(QColor(0, 0, 0, 180))
        text_item.setGraphicsEffect(shadow)
        
        text_item.setDefaultTextColor(COLOR_TEXT_SELECTED if node == self.selected_node else COLOR_TEXT)
        font_size = max(8, 11 - depth * 1.0)
        text_item.setFont(QFont("Segoe UI", int(font_size), QFont.Weight.Bold if node.parent is None else QFont.Weight.Normal))
        text_width = text_item.boundingRect().width()

        text_glow = self.scene.addText(node.text)
        glow_shadow = QGraphicsDropShadowEffect()
        glow_shadow.setBlurRadius(12)
        glow_shadow.setOffset(0, 0)
        glow_shadow.setColor(QColor(255, 255, 255, 60))
        text_glow.setGraphicsEffect(glow_shadow)
        text_glow.setDefaultTextColor(QColor(255, 255, 255, 40))
        text_glow.setFont(QFont("Segoe UI", int(font_size), QFont.Weight.Bold if node.parent is None else QFont.Weight.Normal))
        text_glow.setVisible(node == self.selected_node)
        text_glow.setZValue(0)

        self.visual_nodes.append((dot, text_item, text_width, text_glow))

    def update_animation(self):
        dt = self.elapsed_timer.elapsed() / 1000.0
        self.elapsed_timer.restart()

        # Ограничиваем dt чтобы не было скачков при низком FPS
        dt = min(dt, 0.05)
        self.time_counter += dt * 0.6

        # Эффект 1: Обновляем туманность
        for n in self.nebula_particles:
            n.update_nebula(dt, self.time_counter)

        # Эффект 2: Обновляем искры
        self.sparks = [s for s in self.sparks if not s.is_dead()]
        for s in self.sparks:
            s.update_spark(dt)

        # Эффект 3: Обновляем ripple-волны
        self.ripples = [r for r in self.ripples if not r.is_finished()]
        for r in self.ripples:
            r.update_ring(dt)
            # Удаляем со сцены если закончились
            if r.is_finished():
                self.scene.removeItem(r)

        # Эффект 8: Периодически посылаем импульсы
        if random.random() < 0.01:  # ~раз в 100 кадров
            self.send_tree_impulse()

        # Дыхание
        breath = math.sin(self.time_counter * 0.4) * 1.5
        pulse = 1.0 + 0.12 * math.sin(self.time_counter * 1.8)
        
        def animate_node(node):
            amp_x = 5.0 if node.parent else 2.5
            amp_y = 4.0 if node.parent else 2.0
            node.anim_offset_x = math.sin(self.time_counter + node.phase) * amp_x
            node.anim_offset_y = math.cos(self.time_counter * 0.8 + node.phase) * amp_y
            for child in node.subgoals:
                animate_node(child)

        animate_node(self.root_node)

        # Обновляем микро-частицы на линиях + спавним искры
        for particle, parent_node, child_node in self.edge_particles:
            particle.update_particle(dt)
            px = parent_node.base_x + parent_node.anim_offset_x
            py = parent_node.base_y + parent_node.anim_offset_y
            cx = child_node.base_x + child_node.anim_offset_x
            cy = child_node.base_y + child_node.anim_offset_y
            particle.set_position(px, py, cx, cy)
            
            # Эффект 2: Спавним искры с небольшой вероятностью
            if random.random() < 0.005:
                self.spawn_sparks(px, py, cx, cy, 3)

        self.update_positions_on_scene(breath, pulse)

    def update_positions_on_scene(self, breath=0.0, pulse=1.0):
        for dot, text_item, text_width, text_glow in self.visual_nodes:
            node = dot.node
            x = node.base_x + node.anim_offset_x
            y = node.base_y + node.anim_offset_y
            
            # Эффект 8: Импульс "сознания дерева"
            impulse_scale = 1.0
            if node.pulse_impulse > 0.01:
                impulse_scale = 1.0 + 0.3 * node.pulse_impulse
                node.pulse_impulse *= 0.92  # затухание
            else:
                node.pulse_impulse = 0.0
            
            dot.setPos(x, y + breath * 0.3)
            text_item.setPos(x - text_width / 2, y + dot.radius + 3 + breath * 0.3)
            text_glow.setPos(x - text_width / 2, y + dot.radius + 3 + breath * 0.3)

            if node == self.selected_node:
                dot.setScale(pulse)
            elif not dot.hovered:
                dot.setScale(1.0 * impulse_scale)

        for glow_item, node in self.visual_glows:
            x = node.base_x + node.anim_offset_x
            y = node.base_y + node.anim_offset_y
            glow_item.setPos(x, y)

        for path_item, parent_node, child_node, base_color in self.visual_edges:
            px = parent_node.base_x + parent_node.anim_offset_x
            py = parent_node.base_y + parent_node.anim_offset_y
            cx = child_node.base_x + child_node.anim_offset_x
            cy = child_node.base_y + child_node.anim_offset_y
            path = self.make_bezier_path(px, py, cx, cy)
            path_item.setPath(path)

            flow = (math.sin(self.time_counter * 1.2 + child_node.phase) + 1) / 2
            alpha = int(100 + 80 * flow)
            width = 1.0 + flow * 1.2
            animated_color = QColor(base_color.red(), base_color.green(), base_color.blue(), alpha)
            path_item.setPen(QPen(animated_color, width))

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