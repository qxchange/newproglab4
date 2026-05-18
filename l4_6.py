import numpy as np

# Установка точности вывода для красивого отображения чисел с плавающей точкой
np.set_printoptions(precision=4, suppress=True)

print("--- 1) Умножение произвольных матриц А (3х5) и В (5х2) ---")
A = np.random.randint(1, 10, size=(3, 5))
B = np.random.randint(1, 10, size=(5, 2))
# Используем оператор @ или функцию np.dot()
C1 = A @ B 

print(f"Матрица A (3x5):\n{A}")
print(f"Матрица B (5x2):\n{B}")
print(f"Результат A * B (3x2):\n{C1}\n")


print("--- 2) Умножение матрицы (5х3) на трехмерный вектор ---")
M_5x3 = np.random.randint(1, 10, size=(5, 3))
vec_3 = np.array([2, -1, 3]) # Вектор размерности 3

# Матрично-векторное умножение
res_vec = M_5x3 @ vec_3

print(f"Матрица (5x3):\n{M_5x3}")
print(f"Вектор (3):\n{vec_3}")
print(f"Результат умножения (вектор размерности 5):\n{res_vec}\n")


print("--- 3) Решение произвольной системы линейных уравнений (СЛАУ) ---")
# Пусть СЛАУ имеет вид: M_slau * X = V_slau (размерность 3х3)
M_slau = np.array([[2, 1, 1], 
                   [1, -1, 0], 
                   [3, -1, 2]], dtype=float)
V_slau = np.array([2, -2, 2], dtype=float)

# Решаем с помощью linalg.solve
X = np.linalg.solve(M_slau, V_slau)

print(f"Матрица коэффициентов (3x3):\n{M_slau}")
print(f"Вектор свободных членов:\n{V_slau}")
print(f"Решение системы (вектор X):\n{X}\n")


print("--- 4) Расчет определителя матрицы ---")
M_det = np.array([[4, 7], 
                  [2, 6]], dtype=float)
# Нахождение определителя (дет)
determinant = np.linalg.det(M_det)

print(f"Матрица (2x2):\n{M_det}")
print(f"Определитель: {determinant:.4f}\n")


print("--- 5) Получение обратной и транспонированной матриц ---")
M_square = np.array([[1, 2], 
                     [3, 4]], dtype=float)

M_transposed = M_square.T           # Транспонирование (.T)
M_inverted = np.linalg.inv(M_square) # Обратная матрица (inv)

print(f"Исходная матрица:\n{M_square}")
print(f"Транспонированная матрица:\n{M_transposed}")
print(f"Обратная матрица:\n{M_inverted}\n")


print("--- ДЕМОНСТРАЦИЯ: Определитель (5х5) == Произведение собственных значений ---")
# Создаем случайную матрицу 5х5
M_5x5 = np.random.uniform(1.0, 5.0, size=(5, 5))

# 1. Считаем определитель напрямую
det_direct = np.linalg.det(M_5x5)

# 2. Находим собственные значения матрицы
eigenvalues = np.linalg.eigvals(M_5x5)

# 3. Перемножаем полученные собственные значения
det_via_eigen = np.prod(eigenvalues)

print(f"Матрица 5x5:\n{M_5x5}")
print(f"Собственные значения матрицы:\n{eigenvalues}\n")

# Так как собственные числа могут быть комплексными, берем их вещественную часть .real
# (мнимая часть у произведения будет стремиться к нулю, например, 0.0j)
print(f"1. Определитель, рассчитанный напрямую (det):          {det_direct:.6f}")
print(f"2. Произведение собственных значений (произведение): {det_via_eigen.real:.6f}")
print(f"Равенство доказано? -> {np.isclose(det_direct, det_via_eigen.real)}")
