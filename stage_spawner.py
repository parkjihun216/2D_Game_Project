from math import hypot

import game_world


class StageSpawner:
    INTERVAL = 3.0
    BATCH_SIZE = 2
    MAX_ALIVE = 10
    PLAYER_CLEARANCE = 180

    def __init__(self, player, spawn_points, create_enemy, duration=180):
        self.player = player
        self.spawn_points = spawn_points
        self.create_enemy = create_enemy
        self.duration = duration
        self.next_spawn = self.INTERVAL
        self.cursor = 0

    def update(self, remaining):
        # 갱신이 끝난 뒤 제거해 공격 순회 중 리스트가 바뀌지 않게 합니다.
        enemies = self.player.enemies
        for enemy in tuple(enemies):
            if enemy.health <= 0:
                enemies.remove(enemy)
                game_world.remove_object(enemy)
        if remaining <= 0 or self.player.health <= 0:
            return
        elapsed = self.duration - remaining
        if elapsed < self.next_spawn:
            return
        # 긴 프레임 뒤에도 누락된 웨이브를 한꺼번에 생성하지 않습니다.
        self.next_spawn = elapsed + self.INTERVAL
        spawned = 0
        for _ in range(len(self.spawn_points)):
            if len(enemies) >= self.MAX_ALIVE or spawned >= self.BATCH_SIZE:
                break
            point = self.spawn_points[self.cursor]
            self.cursor = (self.cursor + 1) % len(self.spawn_points)
            _, _, x, y = point
            if abs(x - self.player.x) < self.PLAYER_CLEARANCE:
                continue
            if any(hypot(enemy.x - x, enemy.y - y) < 90 for enemy in enemies):
                continue
            enemy = self.create_enemy(point)
            enemies.append(enemy)
            game_world.add_object(enemy, 1)
            spawned += 1
