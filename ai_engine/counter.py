from ai_engine.utils import calculate_angle

class ExerciseCounter:
    EXERCISE_CONFIG = {
    "squat":      {"left": (23, 25, 27),"right":(24,26,28), "down_angle": 90, "up_angle": 160},
    "bicep_curl": {"left": (11, 13, 15), "right":(12,14,16), "down_angle": 160, "up_angle": 40},
    "push_up":     {"left": (11, 13, 15), "right":(12,14,16), "down_angle": 90, "up_angle": 160},
    }
    def __init__(self, exercise_type="squat"):
        self.exercise_type = exercise_type
        self.cfg = self.EXERCISE_CONFIG[exercise_type]
        self.count = 0
        self.stage = None  # "up" hoặc "down"
        self.feedback = 'Ready'
        self.angle = 0

    def process(self, landmarks):
        l1,l2,l3 = self.cfg['left']
        r1,r2,r3 = self.cfg['right']
        # So sánh tổng gtri của visibility của 2 bên
        left_visibility = landmarks[l1].visibility + landmarks[l2].visibility + landmarks[l3].visibility
        right_visibility = landmarks[r1].visibility + landmarks[r2].visibility + landmarks[r3].visibility
        # Nếu 2 bên đều k rõ thì thoát
        if left_visibility < 1.5 and right_visibility < 1.5:
            self.feedback = 'Move into frame'
            return  self.count, self.angle, self.stage, self.feedback

        # Rõ thì tiếp tục
        if left_visibility > right_visibility:
            j1,j2,j3 = l1,l2,l3
        else:
            j1,j2,j3 = r1,r2,r3

        a = [landmarks[j1].x, landmarks[j1].y]
        b = [landmarks[j2].x, landmarks[j2].y]
        c = [landmarks[j3].x, landmarks[j3].y]

        self.angle = calculate_angle(a, b, c)

        # Logic chuyển trạng thái để đếm rep
        # 1. Bài góc down > up
        if self.cfg['down_angle'] > self.cfg['up_angle']:
            if self.angle > self.cfg["down_angle"]:
                self.stage = "down"
            if self.angle < self.cfg["up_angle"] and self.stage == "down":
                self.stage = "up"
                self.count += 1
                self.feedback = "Good!"
        else:
            if self.angle < self.cfg["down_angle"]:
                self.stage = "down"
            if self.angle > self.cfg["up_angle"] and self.stage == "down":
                self.stage = "up"
                self.count += 1
                self.feedback = "Good!"
        # Thêm feedback cho người tập

        #1. Squat xuống thấp hơn
        if self.exercise_type == 'squat':
            if 100 <= self.angle <= 130 and self.stage != 'down':
                self.feedback = 'Go lower'
            if self.stage == 'down':
                self.feedback = 'Up!'
        #2. Push_up Thẳng lưng lên
        elif self.exercise_type == 'push_up':
            if left_visibility > right_visibility:
                j1,j2,j3 = 11,23,25
            else:
                j1,j2,j3 = 12,24,26
            a = [landmarks[j1].x,landmarks[j1].y]
            b = [landmarks[j2].x,landmarks[j2].y]
            c = [landmarks[j3].x,landmarks[j3].y]
            angle = calculate_angle(a,b,c)
            if angle < 150:
                self.feedback = "Keep back straight"
        #3. Bicep_curl nâng cao hơn
        elif self.exercise_type == "bicep_curl":
            if 60 <= self.angle <= 90 and self.stage == 'down':
                self.feedback = 'Curl higher'
        return self.count, self.angle, self.stage,self.feedback
    
    # Reset bộ đếm
    def reset(self):
        self.count = 0
        self.stage = None  # "up" hoặc "down"
        self.feedback = 'Ready'
        self.angle = 0
