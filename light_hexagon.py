import math
import random
import sys
import colorsys
import pygame

WIDTH, HEIGHT = 900, 900
FPS = 60
MAX_RAYS = 1_000_000

BACKGROUND = (5, 6, 17)
OUTLINE = (225, 224, 199)
TEXT = (245, 245, 240)
GOLD = (255, 211, 115)

CENTER = (WIDTH // 2, HEIGHT // 2 + 35)
HEX_RADIUS = 310
CENTER_RADIUS = 5

# Speed is measured in pixels per second.
RAY_SPEED = 260
RAY_THICKNESS = 2

def make_hexagon(center, radius, sides=6, rotation=-math.pi / 2):
    """Return the vertices of a regular polygon."""
    cx, cy = center
    return [
        (
            cx + radius * math.cos(rotation + 2 * math.pi * i / sides),
            cy + radius * math.sin(rotation + 2 * math.pi * i / sides),
        )
        for i in range(sides)
    ]


def point_on_segment_distance(point, a, b):
    """Distance from point to segment (used to find the nearest wall hit)."""
    px, py = point
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    length_sq = dx * dx + dy * dy
    if length_sq == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length_sq))
    closest = (ax + t * dx, ay + t * dy)
    return math.hypot(px - closest[0], py - closest[1])


def ray_segment_intersection(origin, direction, a, b):
    """
    Find intersection between:
      origin + t * direction, t >= 0
    and segment a--b.
    Returns (t, point) or None.
    """
    ox, oy = origin
    dx, dy = direction
    ax, ay = a
    bx, by = b
    sx, sy = bx - ax, by - ay

    cross = dx * sy - dy * sx
    if abs(cross) < 1e-9:
        return None

    qx, qy = ax - ox, ay - oy
    t = (qx * sy - qy * sx) / cross
    u = (qx * dy - qy * dx) / cross

    if t > 1e-5 and -1e-7 <= u <= 1 + 1e-7:
        return t, (ox + t * dx, oy + t * dy)
    return None


def find_wall_hit(origin, direction, vertices):
    """Return the closest polygon-edge intersection."""
    hits = []
    for i in range(len(vertices)):
        result = ray_segment_intersection(
            origin, direction, vertices[i], vertices[(i + 1) % len(vertices)]
        )
        if result:
            hits.append(result)
    return min(hits, key=lambda item: item[0]) if hits else None


def hsv_to_rgb(h, s=0.85, v=1.0):
    """Convert HSV values to an RGB colour."""
    return tuple(round(channel * 255) for channel in colorsys.hsv_to_rgb((h % 360) / 360, s, v))


class Ray:
    def __init__(self, angle, color, phase="outbound"):
        self.angle = angle
        self.direction = pygame.Vector2(math.cos(angle), math.sin(angle))
        self.color = color
        self.phase = phase
        self.position = pygame.Vector2(CENTER)
        self.wall_point = None
        self.distance = 0.0
        self.age = 0.0
        self.finished = False

    def update(self, dt, vertices):
        if self.finished:
            return None

        self.age += dt
        travel = RAY_SPEED * dt

        if self.phase == "outbound":
            if self.wall_point is None:
                hit = find_wall_hit(CENTER, self.direction, vertices)
                if hit is None:
                    self.finished = True
                    return None
                self.distance, self.wall_point = hit

            remaining = (pygame.Vector2(self.wall_point) - self.position).length()
            if travel >= remaining:
                self.position = pygame.Vector2(self.wall_point)
                self.phase = "inbound"
            else:
                self.position += self.direction * travel

        elif self.phase == "inbound":
            remaining = (pygame.Vector2(CENTER) - self.position).length()
            if travel >= remaining:
                self.position = pygame.Vector2(CENTER)
                self.finished = True
                return "split"
            else:
                self.position -= self.direction * travel

        return None

    def draw(self, surface):
        if self.finished:
            return
        start = CENTER if self.phase == "outbound" else self.wall_point
        end = self.position
        if start is not None:
            # Soft glow plus a crisp coloured ray.
            glow = tuple(min(255, int(c * 0.35)) for c in self.color)
            pygame.draw.line(surface, glow, start, end, 6)
            pygame.draw.line(surface, self.color, start, end, RAY_THICKNESS)
        pygame.draw.circle(surface, self.color, (round(self.position.x), round(self.position.y)), 4)


class LightHexagonGame:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Light Fill the Hexagon")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.title_font = pygame.font.SysFont("arial", 30, bold=True)
        self.subtitle_font = pygame.font.SysFont("arial", 16, bold=True)
        self.label_font = pygame.font.SysFont("arial", 19, bold=True)
        self.number_font = pygame.font.SysFont("arial", 32, bold=True)
        self.small_font = pygame.font.SysFont("arial", 15)

        self.vertices = make_hexagon(CENTER, HEX_RADIUS)
        self.reset()

    def reset(self):
        self.rays = [Ray(random.uniform(0, 2 * math.pi), hsv_to_rgb(320))]
        self.created_count = 1
        self.hue = 320
        self.paused = False
        self.completed = False

    def spawn_split_rays(self, parent):
        if self.created_count >= MAX_RAYS:
            self.completed = True
            return

        # Two new directions are created around the returning ray's direction.
        # A small random offset keeps the pattern varied from run to run.
        base_angle = parent.angle
        spread = math.radians(random.uniform(18, 42))
        angles = [
            base_angle + math.pi - spread,
            base_angle + math.pi + spread,
        ]

        for angle in angles:
            if self.created_count >= MAX_RAYS:
                self.completed = True
                break
            self.hue = (self.hue + random.randint(24, 68)) % 360
            self.rays.append(Ray(angle, hsv_to_rgb(self.hue)))
            self.created_count += 1

        if self.created_count >= MAX_RAYS:
            self.completed = True

    def draw_text(self, text, font, color, center, shadow=False):
        image = font.render(text, True, color)
        rect = image.get_rect(center=center)
        if shadow:
            shadow_image = font.render(text, True, (70, 60, 45))
            self.screen.blit(shadow_image, rect.move(2, 2))
        self.screen.blit(image, rect)

    def draw(self):
        self.screen.fill(BACKGROUND)

        # Heading
        self.draw_text("CAN THE LIGHT FILL THE HEXAGON?", self.title_font,
                       TEXT, (WIDTH // 2, 70), True)
        self.draw_text("EVERY RAY THAT RETURNS TO THE CENTRE SPLITS IN TWO",
                       self.subtitle_font, GOLD, (WIDTH // 2, 105))

        # Hexagon outline
        pygame.draw.polygon(self.screen, OUTLINE, self.vertices, 2)

        # Draw all rays
        for ray in self.rays:
            ray.draw(self.screen)

        # Centre point
        pygame.draw.circle(self.screen, (255, 255, 255), CENTER, CENTER_RADIUS)
        pygame.draw.circle(self.screen, (100, 100, 110), CENTER, CENTER_RADIUS + 3, 1)

        # HUD
        self.draw_text("RAYS", self.label_font, TEXT, (WIDTH // 2 - 210, 760))
        self.draw_text(str(self.created_count), self.number_font, TEXT,
                       (WIDTH // 2 - 210, 800))
        self.draw_text("TARGET", self.label_font, TEXT, (WIDTH // 2 + 210, 760))
        self.draw_text(str(MAX_RAYS), self.number_font, GOLD,
                       (WIDTH // 2 + 210, 800))

        # Progress bar
        bar_width = 440
        bar_x = (WIDTH - bar_width) // 2
        bar_y = 845
        pygame.draw.rect(self.screen, (48, 49, 60),
                        (bar_x, bar_y, bar_width, 10), border_radius=5)
        pygame.draw.rect(self.screen, GOLD,
                         (bar_x, bar_y, int(bar_width * self.created_count / MAX_RAYS), 10),
                        border_radius=5)

        if self.paused:
            self.draw_text("PAUSED  -  Press SPACE to continue",
                           self.label_font, GOLD, (WIDTH // 2, HEIGHT // 2 + 365))
        elif self.completed:
            self.draw_text("100 RAYS REACHED!  -  Press R to play again",
                           self.label_font, GOLD, (WIDTH // 2, HEIGHT // 2 + 365))
        else:
            self.draw_text("SPACE: Pause     R: Restart     ESC: Quit",
                        self.small_font, (155, 160, 180),
                           (WIDTH // 2, HEIGHT - 20))

        pygame.display.flip()

    def run(self):
        running = True
        while running:
            dt = min(self.clock.tick(FPS) / 1000.0, 0.04)

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_ESCAPE:
                        running = False
                    elif event.key == pygame.K_SPACE and not self.completed:
                        self.paused = not self.paused
                    elif event.key == pygame.K_r:
                        self.reset()

            if not self.paused and not self.completed:
                # Iterate over a copy because splitting adds new rays.
                for ray in self.rays[:]:
                    result = ray.update(dt, self.vertices)
                    if result == "split":
                        self.spawn_split_rays(ray)

            self.draw()

        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    LightHexagonGame().run()
