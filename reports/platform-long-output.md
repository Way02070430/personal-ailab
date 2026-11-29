# 1. 变量赋值与打印
编写一个程序，定义三个变量 `name`, `age`, `city`，分别赋值为字符串和整数，最后将它们打印出来。
这段代码展示了 Python 中最基础的数据类型（字符串和整数）以及如何进行变量赋值。
通过 `print` 函数，我们可以将变量的值输出到控制台，这是调试和展示结果的基本方法。

```python
name = "Alice"
age = 25
city = "Beijing"
print(f"My name is {name}, I am {age} years old and live in {city}.")
```

# 2. 用户输入与类型转换
编写一个程序，让用户输入他们的名字和年龄，并将输入的字符串转换为整数进行计算。
`input()` 函数总是返回字符串类型，因此在进行数学运算前必须使用 `int()` 或 `float()` 进行转换。
如果用户输入非数字字符，程序会抛出 `ValueError` 异常，这是初学者需要处理的常见错误。

```python
try:
    user_name = input("请输入你的名字：")
    user_age = int(input("请输入你的年龄："))
    print(f"你好，{user_name}！明年你将 {user_age + 1} 岁。")
except ValueError:
    print("输入无效，年龄必须是数字。")
```

# 3. 条件判断 (if-else)
编写一个程序，判断用户输入的分数是否及格（大于等于 60 分），并输出相应的评语。
`if` 语句用于执行代码块，只有当条件为真时才会运行其中的逻辑。
`else` 子句会在 `if` 条件不满足时执行，确保所有情况都有对应的输出。

```python
score = int(input("请输入分数："))
if score >= 60:
    print("恭喜你，你及格了！")
else:
    print("很遗憾，你需要继续努力学习。")
```

# 4. 嵌套条件判断
编写一个程序，根据年龄和收入判断用户是“青少年”、“成年低收入者”还是“成年人”。
通过组合多个 `if-elif-else` 条件，可以处理更复杂的业务逻辑分支。
使用 `elif` 可以避免重复检查互斥的条件，提高代码效率。

```python
age = int(input("请输入年龄："))
income = float(input("请输入月收入："))

if age < 18:
    print("你是未成年人。")
elif income < 3000:
    print("你是成年低收入者。")
else:
    print("你是一个成年人且收入稳定。")
```

# 5. for 循环遍历列表
创建一个包含 5 个水果名称的列表，并使用 `for` 循环依次打印它们。
`for` 循环是 Python 中最常用的迭代方式，它会自动处理索引和边界问题。
列表中的元素可以是任何数据类型，这里我们使用了字符串类型。

```python
fruits = ["苹果", "香蕉", "橙子", "葡萄", "西瓜"]
for fruit in fruits:
    print(f"我喜欢吃 {fruit}。")
```

# 6. while 循环计数
使用 `while` 循环打印从 1 到 10 的数字，并在每次循环后增加计数器。
`while` 循环需要手动管理循环变量，因此必须确保条件最终变为假，否则会导致死循环。
这种结构常用于不知道确切迭代次数或需要根据动态条件继续循环的场景。

```python
count = 1
while count <= 10:
    print(count)
    count += 1
```

# 7. break 语句跳出循环
编写一个程序，让用户输入数字，一旦输入 7 就立即停止循环并提示用户。
`break` 语句可以无条件地终止当前的 `for` 或 `while` 循环。
这在搜索特定元素或遇到错误条件时需要提前退出循环时非常有用。

```python
number = int(input("请输入一个数字："))
if number == 7:
    print("找到了目标数字 7，停止输入！")
    break
print("程序继续运行...") # 这部分在 break 后不会执行
```

# 8. continue 语句跳过迭代
编写一个程序，遍历 1 到 10，如果数字是偶数则跳过打印，只打印奇数。
`continue` 语句会跳过当前循环体的剩余部分，直接进入下一次迭代。
它常用于过滤数据，在不满足某些条件时忽略当前项而不终止整个循环。

```python
for i in range(1, 11):
    if i % 2 == 0:
        continue
    print(i)
```

# 9. 列表索引与切片
创建一个列表，并访问第一个元素、最后一个元素以及获取中间三个元素的子列表。
列表是有序的集合，可以通过整数索引（从 0 开始）访问特定位置的元素。
切片操作 `[start:end]` 可以方便地提取一段连续的元素，不包含结束索引处的元素。

```python
numbers = [10, 20, 30, 40, 50]
print("第一个:", numbers[0])
print("最后一个:", numbers[-1])
print("中间三个:", numbers[1:4])
```

# 10. 列表方法 append 和 extend
向一个空列表中依次添加元素，然后使用 `extend` 方法一次性添加另一个列表。
`append()` 将单个元素作为一个整体添加到列表末尾，而 `extend()` 会将可迭代对象的所有元素展开加入。
掌握这两种方法对于构建动态数据结构至关重要。

```python
my_list = []
my_list.append(1)
my_list.append(2)
another_list = [3, 4, 5]
my_list.extend(another_list)
print(my_list)
```

# 11. 列表推导式
使用 `for` 循环和 `if` 条件手动创建平方数列表，然后对比使用列表推导式的写法。
列表推导式是一种简洁的语法糖，用于在单行内创建新的列表，代码可读性通常更高。
它的结构为 `[expression for item in iterable if condition]`。

```python
# 传统方式
squares = []
for i in range(5):
    squares.append(i**2)

# 列表推导式
squares_compact = [i**2 for i in range(5)]
print(squares == squares_compact)
```

# 12. 字典键值对操作
创建一个学生信息字典，包含姓名、年龄和成绩，并打印出学生的姓名。
字典是一种键值对数据结构，通过唯一的键（key）来快速访问对应的值（value）。
键必须是不可变类型（如字符串），而值可以是任何数据类型。

```python
student = {"name": "Tom", "age": 20, "score": 95}
print(student["name"])
print(student.get("grade", "未知")) # 使用 get 方法避免 KeyError
```

# 13. 字典遍历与修改
遍历一个字典，打印所有键值对，然后将某个学生的分数更新为 100。
通过 `for key in dict` 可以获取所有键，结合 `dict[key]` 可以访问或修改值。
在遍历字典时直接修改长度可能会报错，但修改单个值通常是安全的。

```python
grades = {"Alice": 85, "Bob": 90}
for name, score in grades.items():
    print(f"{name}: {score}")
grades["Alice"] = 100 # 更新分数
print(grades)
```

# 14. 集合去重与交集
创建两个包含重复元素的列表，转换为集合后找出它们的共同元素。
集合（set）是自动去重的数据结构，适合处理唯一性检查和数学运算。
`&` 运算符用于求两个集合的交集，`|` 用于并集，`-` 用于差集。

```python
list_a = [1, 2, 2, 3, 4]
list_b = [3, 4, 5, 5]
set_a = set(list_a)
set_b = set(list_b)
common_elements = set_a & set_b
print(common_elements)
```

# 15. 元组不可变性
创建一个包含坐标的元组，尝试修改其中的元素并观察结果。
元组（tuple）一旦创建就不能被修改，这保证了数据的完整性。
如果不小心需要修改，必须先将元组转换为列表，操作完成后再转回元组。

```python
point = (10, 20)
# point[0] = 50 # 这将抛出 TypeError: 'tuple' object does not support item assignment
print("原始坐标:", point)
# 正确的修改方式
point = list(point)
point[0] = 50
point = tuple(point)
print("新坐标:", point)
```

# 16. 字符串拼接与格式化
使用 `+` 号拼接两个字符串，并使用 f-string 格式化输出变量。
Python 3.6 引入了 f-string，它是目前最推荐的字符串格式化方式，性能优异且简洁。
旧版的 `%` 格式化或 `.format()` 方法依然可用，但在新项目中使用 f-string 更佳。

```python
greeting = "Hello"
name = "World"
msg = greeting + ", " + name
print(f"{greeting}, {name}!")
```

# 17. 字符串切片与反转
获取一个长字符串的特定部分，并将其整体反转。
切片操作支持负数索引和步长参数，`[::-1]` 是快速反转字符串的常用技巧。
注意切片不会修改原字符串，因为 Python 中的字符串是不可变的。

```python
text = "Python Programming"
part = text[0:6]
reversed_text = text[::-1]
print("部分:", part)
print("反转:", reversed_text)
```

# 18. 字符串方法 strip 和 replace
去除字符串首尾的空格，并将字符串中的特定字符替换为其他字符。
`strip()` 可以去除指定字符集或默认的空格，`replace()` 用于全局替换。
这些方法在数据清洗阶段非常常用，用于标准化输入数据。

```python
dirty_text = "  Hello World!  "
cleaned = dirty_text.strip()
modified = cleaned.replace("World", "Python")
print(modified)
```

# 19. 列表排序与 reverse
对数字列表进行升序和降序排列，并演示 `reverse` 方法的作用。
`sort()` 方法会就地修改原列表，而 `sorted()` 函数返回一个新的排序后列表。
`reverse=True` 参数可以在排序时直接指定降序，避免额外调用反转方法。

```python
nums = [5, 2, 9, 1, 5]
nums.sort()
print("升序:", nums)
nums.reverse()
print("降序:", nums)
# 或者使用 sorted(nums, reverse=True) 不修改原列表
```

# 20. 字典推导式
创建一个平方数对应的字典，键为数字，值为其平方。
字典推导式的语法类似于列表推导式，但结果是一个字典对象。
这种写法比传统的循环构建字典更加紧凑和高效。

```python
squares_dict = {x: x**2 for x in range(6)}
print(squares_dict)
```

# 21. 文件读取 (txt)
打开一个文本文件并读取其全部内容，处理文件不存在的情况。
使用 `with` 语句可以自动管理文件资源的关闭，即使发生异常也能确保文件被正确释放。
`try-except` 块用于捕获 `FileNotFoundError`，防止程序因文件缺失而崩溃。

```python
filename = "sample.txt"
try:
    with open(filename, 'r', encoding='utf-8') as f:
        content = f.read()
        print(content)
except FileNotFoundError:
    print(f"文件 {filename} 不存在，请创建后再运行。")
```

# 22. 文件写入 (txt)
向一个文本文件中追加一行内容，并覆盖原有内容。
`'a'` 模式用于追加写入，`'w'` 模式会清空文件从头开始写。
在写入前建议先检查文件是否已存在，或者明确意图是覆盖还是追加。

```python
with open("output.txt", 'w', encoding='utf-8') as f:
    f.write("第一行内容\n")
    f.write("第二行内容\n")
print("文件写入成功")
```

# 23. JSON 数据序列化
将包含姓名和年龄的字典序列化为 JSON 字符串。
`json.dumps()` 函数可以将 Python 对象转换为 JSON 格式的字符串，便于网络传输或存储。
`indent=4` 参数可以让输出的 JSON 格式更美观，易于阅读。

```python
import json
data = {"name": "Jack", "age": 30, "city": "NYC"}
json_str = json.dumps(data, indent=4)
print(json_str)
```

# 24. JSON 数据反序列化
将之前生成的 JSON 字符串解析回 Python 字典对象。
`json.loads()` 函数执行相反的操作，将 JSON 字符串转换为 Python 原生数据结构。
这是前后端数据交互中最常用的转换步骤之一。

```python
import json
json_str = '{"name": "Jack", "age": 30}'
data_dict = json.loads(json_str)
print(data_dict["name"])
```

# 25. 异常处理 try-except
编写一个除法程序，捕获除零错误并提示用户重新输入。
`try` 块包裹可能出错的代码，`except` 块捕获特定的异常类型（如 `ZeroDivisionError`）。
如果不指定异常类型，`except Exception:` 可以捕获所有未处理的异常，但建议具体化。

```python
try:
    a = int(input("输入被除数："))
    b = int(input("输入除数："))
    result = a / b
    print(f"结果是 {result}")
except ZeroDivisionError:
    print("错误：除数不能为零！")
except ValueError:
    print("错误：请输入有效的数字。")
```

# 26. 自定义函数定义
定义一个计算矩形面积的函数，接收长和宽作为参数。
函数是代码块的可重用单元，使用 `def` 关键字定义，参数列表定义了输入。
返回值使用 `return` 语句指定，调用函数时可以通过变量接收返回值。

```python
def calculate_area(length, width):
    return length * width

area = calculate_area(5, 10)
print(f"面积是 {area}")
```

# 27. 函数默认参数
定义一个函数，为某个参数提供默认值，以便调用时可选。
默认参数在调用函数但未提供该参数时使用，提高了函数的灵活性。
注意：可变对象（如列表、字典）作为默认参数通常会导致意外行为，建议避免。

```python
def greet(name, greeting="Hello"):
    return f"{greeting}, {name}!"

print(greet("Alice")) # 使用默认值
print(greet("Bob", "Hi")) # 自定义值
```

# 28. 递归函数求和
编写一个递归函数，计算从 1 到 n 的整数之和。
递归函数在内部调用自身，直到达到基准情况（base case）才停止。
对于大数值，递归可能导致栈溢出，迭代通常是更优的选择。

```python
def recursive_sum(n):
    if n <= 1:
        return n
    return n + recursive_sum(n - 1)

print(recursive_sum(5)) # 输出 15
```

# 29. Lambda 表达式
使用匿名函数 `lambda` 创建一个计算平方根的函数。
Lambda 表达式是一种简洁的写单行函数的语法，常用于高阶函数的参数。
虽然功能强大，但在逻辑复杂时可读性不如普通 `def` 定义的函数。

```python
square_root = lambda x: x ** 0.5
print(square_root(16)) # 输出 4.0
```

# 30. 列表映射 map 函数
使用内置 `map` 函数将列表中每个数字乘以 2，生成新列表。
`map()` 接受一个函数和一个可迭代对象，返回一个新的迭代器。
在 Python 3 中，`map` 返回的是迭代器，需要转换为列表才能看到结果。

```python
numbers = [1, 2, 3, 4]
doubled = list(map(lambda x: x * 2, numbers))
print(doubled)
```

# 31. 列表过滤 filter 函数
使用 `filter` 函数筛选出列表中所有大于 5 的数字。
`filter()` 接收一个布尔函数和一个列表，返回满足条件的元素组成的迭代器。
结合 `lambda` 表达式可以非常快速地实现数据清洗逻辑。

```python
numbers = [1, 3, 5, 7, 9, 11]
greater_than_five = list(filter(lambda x: x > 5, numbers))
print(greater_than_five)
```

# 32. 生成器函数 yield
编写一个生成器，每次调用 `next()` 时产生下一个斐波那契数。
使用 `yield` 关键字可以让函数暂停并保存状态，实现惰性计算。
生成器非常适合处理大型数据集或无限序列，节省内存占用。

```python
def fibonacci(n):
    a, b = 0, 1
    for _ in range(n):
        yield a
        a, b = b, a + b

fib_gen = fibonacci(5)
print(next(fib_gen)) # 0
print(next(fib_gen)) # 1
```

# 33. 装饰器基础
定义一个装饰器，在函数执行前后打印日志信息。
装饰器本质上是一个高阶函数，接收另一个函数并返回包装后的函数。
它常用于增强功能（如权限检查、计时）而不修改原函数代码。

```python
def my_decorator(func):
    def wrapper(*args, **kwargs):
        print("Before function call")
        result = func(*args, **kwargs)
        print("After function call")
        return result
    return wrapper

@my_decorator
def say_hello():
    return "Hello"

print(say_hello())
```

# 34. 类与对象基础
定义一个简单的 `Person` 类，包含姓名属性和一个介绍方法。
类是对象的蓝图，使用 `class` 关键字定义，`__init__` 是构造函数。
实例化类时传入参数初始化属性，通过点运算符访问属性和调用方法。

```python
class Person:
    def __init__(self, name):
        self.name = name
    
    def introduce(self):
        return f"你好，我是 {self.name}"

p = Person("Alice")
print(p.introduce())
```

# 35. 继承与多态
定义一个基类 `Animal` 和一个子类 `Dog`，重写 `make_sound` 方法。
继承允许子类复用父类的代码，并通过重写（override）实现特定行为。
多态体现在不同对象调用同一方法时产生不同的输出结果。

```python
class Animal:
    def make_sound(self):
        return "Some sound"

class Dog(Animal):
    def make_sound(self):
        return "Woof!"

animals = [Animal(), Dog()]
for animal in animals:
    print(animal.make_sound())
```

# 36. 私有属性与封装
在类中使用双下划线前缀定义私有属性，防止外部直接访问。
Python 通过名称修饰（name mangling）实现“私有”，虽然并非绝对安全。
封装隐藏了内部实现细节，只暴露必要的接口给外界使用。

```python
class BankAccount:
    def __init__(self, balance):
        self.__balance = balance
    
    def get_balance(self):
        return self.__balance

acc = BankAccount(100)
# print(acc.__balance) # 报错，访问私有属性困难
print(acc.get_balance())
```

# 37. 静态方法与类方法
在类中定义 `@staticmethod` 和 `@classmethod` 两种特殊类型的方法。
`@staticmethod` 不需要访问实例或类状态，而 `@classmethod` 可以接收类本身作为第一个参数。
它们常用于工具函数或工厂模式，创建对象时提供不同的初始化方式。

```python
class MathUtils:
    @staticmethod
    def add(a, b):
        return a + b
    
    @classmethod
    def create_zero(cls):
        return cls(0) # 假设类有 __init__ 接收参数

print(MathUtils.add(1, 2))
obj = MathUtils.create_zero()
```

# 38. 文件处理 CSV
使用 `csv` 模块读取一个包含姓名的 CSV 文件。
`csv.reader` 可以将文件行解析为列表的列表，方便逐行处理数据。
CSV 格式广泛用于存储表格数据，Python 提供了标准库支持无需第三方包。

```python
import csv
with open('names.csv', 'r', encoding='utf-8') as f:
    reader = csv.reader(f)
    for row in reader:
        print(row[0]) # 打印第一列
```

# 39. 多线程基础 threading
创建两个线程同时执行耗时任务，展示并发执行的效果。
`threading.Thread` 类用于启动新线程，多个线程共享同一进程的资源。
注意：Python 的 GIL（全局解释器锁）使得 CPU 密集型任务无法真正并行。

```python
import threading
import time

def task(name):
    print(f"{name} 开始")
    time.sleep(1)
    print(f"{name} 结束")

t1 = threading.Thread(target=task, args=("Thread 1",))
t2 = threading.Thread(target=task, args=("Thread 2",))
t1.start()
t2.start()
t1.join()
t2.join()
```

# 40. 线程同步锁 Lock
使用 `threading.Lock` 保护共享资源，防止多线程竞争导致数据错误。
当多个线程同时访问同一变量时，锁确保同一时间只有一个线程能操作该变量。
这是解决“竞态条件”（Race Condition）问题的标准方法。

```python
import threading

lock = threading.Lock()
counter = 0

def increment():
    global counter
    for _ in range(10000):
        with lock: # 自动加锁和解锁
            counter += 1

threads = [threading.Thread(target=increment) for _ in range(5)]
for t in threads: t.start()
for t in threads: t.join()
print(f"最终计数：{counter}")
```

# 41. 异步编程 asyncio
使用 `async/await` 语法编写非阻塞的 I/O 密集型任务。
`asyncio` 是 Python 3.5+ 引入的异步框架，适合高并发网络请求场景。
相比多线程，异步 IO 在单个线程中通过切换上下文实现并发，开销更小。

```python
import asyncio

async def fetch_data(name):
    print(f"正在获取 {name}...")
    await asyncio.sleep(1) # 模拟等待
    return f"{name} 数据"

async def main():
    tasks = [fetch_data("A"), fetch_data("B")]
    results = await asyncio.gather(*tasks)
    print(results)

asyncio.run(main())
```

# 42. 单元测试 unittest
使用 `unittest` 框架编写一个测试类，测试一个简单的加法函数。
`unittest.TestCase` 提供了断言方法（如 `assertEqual`），用于验证程序行为。
运行测试脚本会生成详细的报告，指出哪些用例通过，哪些失败。

```python
import unittest

def add(a, b):
    return a + b

class TestAdd(unittest.TestCase):
    def test_add_integers(self):
        self.assertEqual(add(1, 2), 3)

if __name__ == '__main__':
    unittest.main()
```

# 43. 正则表达式 re
使用 `re` 模块验证用户输入的邮箱格式是否合法。
正则表达式提供了强大的模式匹配能力，用于文本提取和验证。
`re.match()` 检查字符串开头是否匹配，`re.search()` 查找任意位置匹配。

```python
import re
email = "user@example.com"
pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
if re.match(pattern, email):
    print("邮箱格式正确")
else:
    print("邮箱格式错误")
```

# 44. 模块导入与包结构
演示如何从本地目录导入自定义模块，并理解包（package）的概念。
`import module_name` 会加载指定的 `.py` 文件，`from module import func` 更灵活。
在文件夹中创建 `__init__.py` 文件可以将该目录视为 Python 包。

```python
# utils.py
def hello():
    return "Hello from utils"

# main.py
import utils
print(utils.hello())
```

# 45. 异常自定义 Exception
定义一个自定义异常类 `InvalidAgeError`，在特定逻辑中抛出它。
继承自 `Exception` 类的子类可以创建具有特定语义的异常。
这使得错误处理更加精确，便于区分不同类型的业务逻辑错误。

```python
class InvalidAgeError(Exception):
    pass

age = int(input("输入年龄："))
if age < 0:
    raise InvalidAgeError("年龄不能为负数")
```

# 46. 上下文管理器 with
创建一个自定义类实现 `__enter__` 和 `__exit__`，模拟文件操作。
上下文管理器允许在 `with` 语句中自动执行资源获取和释放逻辑。
它封装了复杂的清理工作（如关闭数据库连接、锁释放），提高代码健壮性。

```python
class FileManager:
    def __init__(self, filename):
        self.filename = filename
    
    def __enter__(self):
        print(f"打开 {self.filename}")
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        print("关闭文件")

with FileManager("data.txt") as f:
    pass # 执行代码
```

# 47. 日期时间 datetime
使用 `datetime` 模块获取当前时间并计算两个时间点之间的差值。
`datetime.now()` 返回当前的日期时间对象，支持多种格式转换。
日期运算（如加一天、减一年）是处理日志、过期检查等场景的常用需求。

```python
from datetime import datetime, timedelta
now = datetime.now()
later = now + timedelta(days=1)
print(f"今天: {now}")
print(f"明天: {later}")
```

# 48. 随机数与抽样 random
生成一个范围内的随机整数，并从列表中随机抽取一个元素。
`random` 模块提供了多种概率分布和抽样算法，适用于游戏、抽奖等场景。
注意 `random.choice()` 是从序列中均匀随机选择，而非加权选择。

```python
import random
numbers = [1, 2, 3, 4, 5]
print(random.randint(1, 10))
print(random.choice(numbers))
```

# 49. 类型提示 Type Hinting
在函数参数和返回值前添加类型注解，如 `def add(a: int, b: int) -> int:`。
类型提示帮助 IDE 进行智能补全和静态代码检查（配合 mypy 等工具）。
Python 是动态语言，类型提示不影响运行时的类型转换，但能显著提升代码质量。

```python
from typing import List

def get_names() -> List[str]:
    return ["Alice", "Bob"]

name: str = "Charlie"
print(name)
```

# 50. 数据类 dataclass
使用 `@dataclass` 装饰器快速定义包含多个属性的类，自动生成 `__init__` 等。
`dataclasses` 模块减少了样板代码，特别适合定义数据结构而非复杂业务逻辑。
它会自动生成比较方法（如 `__eq__`），简化对象比较操作。

```python
from dataclasses import dataclass

@dataclass
class Student:
    name: str
    age: int

s = Student("Tom", 20)
print(s.name, s.age)
```

# 51. 上下文管理器装饰器 @contextmanager
使用 `contextlib` 库的 `@contextmanager` 装饰器简化上下文管理器的编写。
它允许用生成器语法编写 `with` 语句，代码更简洁易读。
适用于临时修改环境变量、文件锁定等需要自动清理的场景。

```python
from contextlib import contextmanager

@contextmanager
def open_file(filename):
    f = open(filename, 'r')
    try:
        yield f
    finally:
        f.close()

with open_file("test.txt") as f:
    print(f.read())
```

# 52. itertools 无限迭代器
使用 `itertools.count` 创建一个无限的整数计数器。
`itertools` 模块提供了高性能的迭代工具，适合处理大数据流。
无限迭代器在需要持续生成数据（如 ID 生成、定时器）时非常有用。

```python
from itertools import count
counter = count(start=1)
print(next(counter)) # 1
print(next(counter)) # 2
```

# 53. collections 默认字典 defaultdict
使用 `defaultdict` 自动为不存在的键提供默认值，避免手动初始化。
`defaultdict(int)` 会自动给缺失的键赋值 0，非常适合统计计数任务。
它比普通字典更简洁，减少了在循环中检查键是否存在的代码量。

```python
from collections import defaultdict
counts = defaultdict(int)
for x in ["a", "b", "a", "c"]:
    counts[x] += 1
print(dict(counts)) # {'a': 2, 'b': 1, 'c': 1}
```

# 54. collections 有序字典 OrderedDict
使用 `OrderedDict` 保持字典的插入顺序（在 Python 3.7+ 普通字典已支持，但此例展示旧版兼容）。
虽然现代 Python 字典已有序，但在处理需要显式保证顺序的历史数据时仍有用。
`OrderedDict` 提供了额外的方法，如移动键到末尾、删除特定键等。

```python
from collections import OrderedDict
od = OrderedDict()
od['first'] = 1
od['second'] = 2
print(list(od.keys())) # ['first', 'second']
```

# 55. heapq 堆排序
使用 `heapq` 模块实现最小堆，快速获取列表中的最小元素。
堆是一种特殊的树形结构，支持 O(log n) 时间的插入和删除最小值操作。
常用于任务调度、Top K 算法等场景，效率优于直接对列表排序。

```python
import heapq
nums = [3, 1, 4, 1, 5, 9]
heapq.heapify(nums) # O(n) 转换为堆
print(heapq.heappop(nums)) # 输出 1 (最小值)
```

# 56. functools 高阶函数 partial
使用 `functools.partial` 固定函数的部分参数，生成新函数。
`partial` 允许你在调用时预先设置某些参数的值，减少重复代码。
这在回调函数或配置化接口调用中非常常见。

```python
from functools import partial
def power(x, y):
    return x ** y

square = partial(power, y=2)
print(square(3)) # 9
```

# 57. inspect 模块获取函数信息
使用 `inspect` 模块查看函数的签名、参数数量和默认值。
`inspect.getsource()` 可以获取函数的源代码字符串，用于动态分析。
这在调试器、代码生成器或元编程工具中非常强大。

```python
import inspect
def func(a, b=10):
    pass
print(inspect.signature(func)) # (a, b=10)
```

# 58. platform 模块获取系统信息
使用 `platform` 模块检测当前运行的操作系统和 Python 版本。
这些函数常用于编写跨平台脚本，根据环境调整行为。
例如，在 Linux 上执行 shell 命令，而在 Windows 上使用 cmd。

```python
import platform
print(platform.system()) # 'Linux', 'Windows', 'Darwin'
print(platform.python_version())
```

# 59. logging 模块记录日志
使用 `logging` 模块配置不同级别的日志（DEBUG, INFO, WARNING），并写入文件。
相比 `print`，日志系统支持分级、格式化和持久化存储，便于生产环境排查问题。
在生产代码中应始终使用 `logging` 而不是直接打印调试信息。

```python
import logging
logging.basicConfig(filename='app.log', level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logging.info("应用启动")
```

# 60. argparse 命令行参数解析
使用 `argparse` 库解析脚本启动时的命令行参数，如 `--name value`。
这使得脚本具有更强的交互性和配置能力，符合 Unix/Linux 工具的标准。
可以定义必需参数、可选参数以及类型转换规则。

```python
import argparse
parser = argparse.ArgumentParser()
parser.add_argument('--name', default='Guest')
args = parser.parse_args()
print(f"Hello, {args.name}")
# python script.py --name Alice
```

# 61. shutil 文件操作
使用 `shutil` 模块复制文件和目录，处理复杂的文件系统操作。
`shutil.copy()` 和 `shutil.copytree()` 比标准库的 `os` 模块更强大且安全。
它还能处理权限、元数据（如时间戳）的保留。

```python
import shutil
shutil.copy('source.txt', 'dest.txt')
# shutil.copytree('src_dir', 'dst_dir')
```

# 62. glob 文件模式匹配
使用 `glob` 模块查找符合特定模式的文件，如所有 `.txt` 文件。
`glob.glob()` 返回匹配的文件路径列表，支持通配符（*、?）。
这是替代 `os.listdir` + 手动过滤的高效方法。

```python
import glob
files = glob.glob('*.py')
print(files)
```

# 63. os 路径操作
使用 `os.path` 模块检查文件是否存在、获取绝对路径或判断是否为目录。
虽然 `pathlib` 是现代推荐方式，但 `os.path` 兼容性最好，功能最全。
这些函数在构建文件系统工具时是基础必备技能。

```python
import os
print(os.path.exists("file.txt"))
print(os.path.abspath("."))
```

# 64. urllib 网络请求
使用 `urllib.request` 发送 HTTP GET 请求获取网页内容。
无需第三方库即可进行基本的网络爬虫操作，适合简单的数据抓取任务。
注意处理 SSL 证书验证和连接超时等异常情况。

```python
import urllib.request
response = urllib.request.urlopen('https://www.python.org')
print(response.read().decode('utf-8'))
```

# 65. requests 第三方库安装与基础
演示如何安装 `requests` 库（pip install requests）并发送请求。
`requests` 是 Python 中最流行的 HTTP 客户端，API 设计比标准库更友好。
它自动处理编码、重定向和 SSL，简化了网络编程。

```python
# 需先 pip install requests
import requests
r = requests.get('https://api.github.com')
print(r.status_code)
print(r.json())
```

# 66. requests POST 表单提交
使用 `requests` 发送带有表单数据的 POST 请求，模拟登录或提交数据。
`data` 参数用于发送键值对形式的表单，`json` 参数则直接序列化 JSON。
理解两者的区别对于后端接口对接非常重要。

```python
import requests
response = requests.post('https://httpbin.org/post', data={'key': 'value'})
print(response.text)
```

# 67. socket 原始 TCP 通信
使用 `socket` 模块创建简单的 TCP 客户端和服务端，实现自定义协议通信。
这是网络编程的基石，虽然繁琐但提供了最底层的控制能力。
通常用于构建高性能服务器或学习网络原理。

```python
import socket
# Server
s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
s.bind(('localhost', 9999))
s.listen()
conn, addr = s.accept()
data = conn.recv(1024)
print(data.decode())
```

# 68. threading 线程池 ThreadPoolExecutor
使用 `concurrent.futures` 中的 `ThreadPoolExecutor` 管理线程池。
它比手动创建和管理线程更简单，能自动复用线程资源，提高效率。
适合处理大量 I/O 密集型任务，避免频繁创建销毁线程的开销。

```python
from concurrent.futures import ThreadPoolExecutor
with ThreadPoolExecutor(max_workers=5) as executor:
    futures = [executor.submit(print, i) for i in range(10)]
```

# 69. asyncio 异步 HTTP 请求 aiohttp
使用 `aiohttp` 库在异步环境中发送 HTTP 请求，结合 `async/await`。
这是处理高并发网络请求的最佳实践，性能远超同步方式。
需要配合事件循环（Event Loop）运行，适合 Web 服务器和爬虫。

```python
import asyncio
import aiohttp
async def fetch(session, url):
    async with session.get(url) as resp:
        return await resp.text()
```

# 70. multiprocessing CPU 密集型并行
使用 `multiprocessing` 模块利用多核 CPU 并行计算，突破 GIL 限制。
对于 CPU 密集任务（如数值计算、图像处理），多线程无效，必须用多进程。
每个进程拥有独立的 Python 解释器和内存空间。

```python
from multiprocessing import Pool
def compute(x):
    return x * x
with Pool() as p:
    results = p.map(compute, range(10))
```

# 71. pickle 对象序列化
使用 `pickle` 模块将 Python 对象序列化为二进制文件，实现持久化存储。
`pickle` 只能用于 Python 对象，且存在安全风险（不可信数据）。
它比 JSON 更强大，能保存任意 Python 对象结构（如类实例、函数）。

```python
import pickle
data = {"key": "value"}
with open("data.pkl", "wb") as f:
    pickle.dump(data, f)
```

# 72. csv.DictReader 字典式读取
使用 `csv.DictReader` 将 CSV 文件每一行直接解析为字典，键为表头。
这比 `csv.reader` 更易用，特别适合处理带有复杂表头的表格数据。
常用于 Excel 导出数据的导入和数据库字段的映射。

```python
import csv
with open('data.csv') as f:
    reader = csv.DictReader(f)
    for row in reader:
        print(row['name'])
```

# 73. shelve 字典式数据库
使用 `shelve` 模块创建基于磁盘的 Python 字典数据库，支持键值存储。
它底层通常是 pickle，提供了类似数据库的操作接口（get, set, delete）。
适合快速原型开发或轻量级数据缓存，无需学习 SQL。

```python
import shelve
with shelve.open('mydb') as db:
    db['user1'] = {'name': 'Alice'}
    print(db['user1'])
```

# 74. xml.etree.ElementTree XML 解析
使用 `ElementTree` 解析简单的 XML 文件，提取节点内容。
这是 Python 内置的 XML 处理库，比 DOM 轻量且速度快。
常用于配置文件、数据交换格式（如 RSS, SOAP）的处理。

```python
import xml.etree.ElementTree as ET
tree = ET.parse('data.xml')
root = tree.getroot()
print(root.findchild('item').text)
```

# 75. yaml 第三方库加载配置
使用 `PyYAML` 库读取 YAML 配置文件，解析为 Python 字典。
YAML 比 JSON 更易读，支持注释和复杂结构，常用于 Docker 或 K8s 配置。
安装命令：pip install PyYAML。

```python
import yaml
with open('config.yaml') as f:
    config = yaml.safe_load(f)
print(config['database']['host'])
```

# 76. subprocess 执行系统命令
使用 `subprocess` 模块在 Python 中运行外部程序，如 `ls`, `git`, `docker`。
这是调用操作系统原生功能的桥梁，功能强大但需谨慎处理输入输出。
推荐使用列表形式传递命令参数以避免 Shell 注入漏洞。

```python
import subprocess
result = subprocess.run(['ls', '-l'], capture_output=True, text=True)
print(result.stdout)
```

# 77. datetime timezone 时区处理
使用 `datetime.timezone` 和 `pytz` 处理不同时区的日期转换。
全球业务应用必须正确处理 UTC 和本地时间的转换，避免“时区 bug"。
推荐使用 `datetime.fromtimestamp(tz=...)` 进行标准化操作。

```python
from datetime import datetime, timezone
now_utc = datetime.now(timezone.utc)
print(now_utc)
```

# 78. re.compile 预编译正则
使用 `re.compile()` 预先编译正则表达式，提高多次匹配的效率。
对于需要在循环中反复使用的模式，预编译对象能显著减少解析开销。
这也是优化高性能文本处理代码的常用技巧。

```python
pattern = re.compile(r'\d+')
matches = pattern.findall("123 abc 456")
```

# 79. collections Counter 计数统计
使用 `Counter` 类快速统计列表中元素出现的频率。
它是字典的子类，专门用于计数操作，支持高效的数学运算（加减）。
在数据分析、词频统计等场景中非常常用。

```python
from collections import Counter
c = Counter(['a', 'b', 'a', 'c'])
print(c.most_common(1)) # [('a', 2)]
```

# 80. deque 双端队列
使用 `deque` 作为高效的栈或队列，支持两端快速插入和删除。
相比列表，`deque` 在首尾操作的时间复杂度为 O(1)，适合频繁变长的场景。
常用于实现缓存（LRU Cache）或滑动窗口算法。

```python
from collections import deque
d = deque([1, 2, 3])
d.appendleft(0)
print(d.popleft()) # 0
```

# 81. logging RotatingFileHandler
配置 `RotatingFileHandler`，使日志文件达到一定大小后自动分割归档。
防止单个日志文件无限增长占满磁盘空间，是生产环境必备功能。
通过设置 `maxBytes` 和 `backupCount` 控制备份策略。

```python
from logging.handlers import RotatingFileHandler
handler = RotatingFileHandler('app.log', maxBytes=10240, backupCount=3)
```

# 82. json.JSONEncoder 自定义序列化
重写 `JSONEncoder` 类，处理 Python 中无法直接序列化的对象（如日期）。
默认 JSON 编码器不支持 `datetime` 或自定义类实例，需要扩展功能。
通过 `default` 方法指定如何处理未知类型，保证数据完整性。

```python
import json
from datetime import datetime
class CustomEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        return super().default(obj)
```

# 83. argparse ArgumentParser add_argument_group
使用 `add_argument_group` 将参数分组，提高命令行界面的可读性。
复杂的脚本往往有多个功能模块，分组能让用户清楚知道哪些参数属于哪个功能。
这属于 CLI 工具设计的最佳实践之一。

```python
parser.add_argument_group('Global options', 'Options for all commands')
```

# 84. unittest Mock 模拟对象
使用 `unittest.mock` 库模拟外部依赖（如数据库、网络），编写隔离的单元测试。
Mock 允许你在不依赖真实环境的情况下测试代码逻辑，提高测试稳定性。
常用于测试涉及第三方 API 或文件 I/O 的功能模块。

```python
from unittest.mock import MagicMock
mock_db = MagicMock()
mock_db.query.return_value = [1, 2]
```

# 85. pytest 框架基础
介绍 `pytest` 框架，它比 `unittest` 更简洁，支持自动发现测试用例。
`pytest` 通过装饰器（如 `@pytest.fixture`）管理依赖注入和测试隔离。
它是 Python 社区中最流行的现代测试工具。

```python
def test_add():
    assert add(1, 2) == 3
```

# 86. pytest fixture 依赖注入
使用 `fixture` 创建可复用的设置代码，避免在每个测试中重复初始化资源。
Fixture 可以标记为 `autouse=True` 自动运行，或按需调用，极大提升测试效率。
这是编写大型、复杂项目测试套件的关键技术。

```python
@pytest.fixture
def setup_db():
    db = connect()
    yield db
    db.close()
```

# 87. pytest parametrize 参数化测试
使用 `@pytest.mark.parametrize` 将同一测试用例运行多次，传入不同参数。
这减少了代码重复，确保逻辑在各种输入条件下都能正常工作。
是编写健壮单元测试的重要技巧。

```python
@pytest.mark.parametrize("a,b,expected", [(1,2,3), (5,5,10)])
def test_sum(a, b, expected):
    assert a + b == expected
```

# 88. http.server 简易 Web 服务器
使用 `http.server` 模块快速启动一个只读文件服务器，无需安装框架。
适合演示、调试或简单的静态资源托管场景。
代码量极少，但功能有限，不支持动态内容生成。

```python
from http.server import HTTPServer, SimpleHTTPRequestHandler
server = HTTPServer(('localhost', 8000), SimpleHTTPRequestHandler)
server.serve_forever()
```

# 89. flask 快速 Web 框架
安装 `Flask` 并编写一个简单的 Hello World 路由。
Flask 是微框架，轻量且灵活，适合构建 API 和小型 Web 应用。
它不强制依赖数据库或模板引擎，开发者可自由选择扩展。

```python
from flask import Flask
app = Flask(__name__)
@app.route('/')
def hello(): return "Hello"
```

# 90. flask request/response
在 Flask 中访问请求参数和返回 JSON 数据。
Flask 的 `request` 对象封装了 HTTP 请求细节，`jsonify` 用于返回 JSON。
理解请求生命周期是构建 Web API 的基础。

```python
@app.route('/data')
def get_data():
    name = request.args.get('name')
    return jsonify({"message": f"Hi {name}"})
```

# 91. flask template rendering
使用 Jinja2 模板引擎渲染 HTML 页面，实现动态内容。
Flask 内置支持 Jinja2，允许在 HTML 中使用变量和控制结构。
这是构建用户友好型 Web 界面的核心功能。

```python
from flask import render_template
@app.route('/user/<name>')
def show_user(name):
    return render_template('profile.html', user=name)
```

# 92. flask database SQLAlchemy
集成 `SQLAlchemy` ORM，定义数据库模型并执行查询。
ORM 将 SQL 操作转换为 Python 类和方法，降低数据库编程难度。
Flask-SQLAlchemy 扩展提供了开箱即用的数据库配置支持。

```python
from flask_sqlalchemy import SQLAlchemy
db = SQLAlchemy(app)
class User(db.Model): pass
```

# 93. celery 异步任务队列
使用 `Celery` 将耗时任务放入消息队列（如 Redis）后台执行。
适合处理邮件发送、报表生成等不需要立即返回结果的任务。
实现了生产者和消费者的解耦，提升系统吞吐量。

```python
from celery import Celery
app = Celery('tasks', broker='redis://localhost/0')
@app.task
def send_email(): pass
```

# 94. django ORM 模型定义
使用 Django 框架的 `models` 模块定义数据库表结构。
Django 的模型类直接映射到数据库，支持自动迁移和关系管理。
这是 Django 开发中最核心的部分之一。

```python
from django.db import models
class Post(models.Model): title = models.CharField(max_length=100)
```

# 95. django views and urls
编写 Django View 函数并配置 `urls.py` 映射路径。
URL 反向解析允许在模板中生成正确的 URL，避免硬编码。
这是实现 MVC/MVT 架构的基础步骤。

```python
from django.urls import path
from . import views
urlpatterns = [path('', views.home, name='home')]
```

# 96. django forms 表单处理
使用 Django Forms 创建安全的数据输入表单，包含验证逻辑。
表单自动处理 CSRF 保护、字段类型转换和错误消息显示。
极大减少了手动编写 HTML 和验证代码的工作量。

```python
from django import forms
class ContactForm(forms.Form): name = forms.CharField()
```

# 97. django authentication 用户登录
配置 Django 内置的认证系统，实现用户注册、登录和注销。
Django 提供了完整的会话管理和密码哈希机制，安全且易用。
这是构建任何用户驱动 Web 应用的必备功能。

```python
from django.contrib.auth import login, logout
login(request, user)
```

# 98. django class-based views
使用类视图（CBV）替代函数视图，复用逻辑并简化代码。
`ListView`, `DetailView` 等通用视图处理了常见的 CRUD 操作。
对于标准业务逻辑，CBV 能显著减少样板代码。

```python
from django.views.generic import ListView
class ProductView(ListView): model = Product
```

# 99. django signals 信号机制
使用 Django Signals 解耦模块，当模型实例创建时自动触发其他动作。
信号允许在不修改模型代码的情况下响应数据库事件（如保存、删除）。
适用于日志记录、通知发送等副作用操作。

```python
from django.db.models.signals import post_save
from django.dispatch import receiver
@receiver(post_save) def my_signal_handler(sender, instance, **kwargs): pass
```

# 100. pandas 数据读取与清洗
使用 `pandas` 读取 CSV 文件并处理缺失值、重复行。
Pandas 是数据分析的事实标准，提供了强大的 DataFrame 结构。
数据预处理（清洗）是分析前的必要步骤。

```python
import pandas as pd
df = pd.read_csv('data.csv')
df.dropna(inplace=True)
```

# 101. pandas 数据筛选与分组
使用布尔索引筛选特定行，使用 `groupby` 进行聚合统计。
这是数据分析中最常见的操作，用于提取洞察和生成报表。
Pandas 的链式调用语法使得代码非常简洁流畅。

```python
sales = df.groupby('region')['revenue'].sum()
```

# 102. numpy 数组运算
使用 `numpy` 创建多维数组并进行向量化数学运算。
NumPy 比 Python 原生列表快得多，是科学计算的基础。
矩阵乘法、线性代数等操作在 NumPy 中非常高效。

```python
import numpy as np
arr = np.array([1, 2, 3])
print(arr * 2)
```

# 103. matplotlib 数据可视化
使用 `matplotlib` 绘制简单的折线图或柱状图。
Matplotlib 提供了极高的自定义能力，适合出版级图表。
常用于展示数据分析结果和趋势。

```python
import matplotlib.pyplot as plt
plt.plot([1,2,3], [1,4,9])
plt.show()
```

# 104. seaborn 统计绘图
使用 `seaborn` 库绘制热力图、箱线图等高级统计图表。
Seaborn 基于 Matplotlib，但默认样式更美观，内置了统计可视化功能。
适合快速探索数据分布和关系。

```python
import seaborn as sns
sns.heatmap(df.corr())
```

# 105. scipy 科学计算库
使用 `scipy` 进行数值积分、优化或信号处理。
Scipy 建立在 NumPy 之上，提供了广泛的科学计算算法。
常用于物理模拟、机器学习和工程计算。

```python
from scipy.integrate import quad
result, error = quad(f, a, b)
```

# 106. sklearn 机器学习流程
使用 `sklearn` 加载数据集并划分训练集和测试集。
Scikit-learn 提供了完整的机器学习管道（Pipeline），简化了建模过程。
这是进入数据科学领域的首选库。

```python
from sklearn.model_selection import train_test_split
X_train, X_test, y_train, y_test = train_test_split(X, y)
```

# 107. sklearn 线性回归模型
训练一个简单的线性回归模型并进行预测评估。
回归分析用于预测连续数值，是机器学习入门的经典案例。
使用 `R2` 分数和均方误差（MSE）来评估模型性能。

```python
from sklearn.linear_model import LinearRegression
model = LinearRegression()
model.fit(X_train, y_train)
```

# 108. tensorflow 深度学习基础
安装 TensorFlow 并创建一个简单的神经网络层。
TensorFlow 是 Google 开发的深度学习框架，支持大规模并行计算。
Keras API 提供了高层接口，易于上手。

```python
import tensorflow as tf
from tensorflow import keras
model = keras.Sequential([keras.layers.Dense(10)])
```

# 109. opencv 图像处理
使用 `opencv-python` 读取图片并转换为灰度图。
OpenCV 是计算机视觉领域的工业标准库，功能极其丰富。
广泛用于人脸识别、物体检测和图像增强。

```python
import cv2
img = cv2.imread('photo.jpg')
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
```

# 110. PIL/Pillow 图片操作
使用 `Pillow` 库调整图片尺寸并添加水印文字。
Pillow 是 Python Imaging Library (PIL) 的维护版，API 更现代。
适合简单的图像编辑任务，如裁剪、旋转和滤镜。

```python
from PIL import Image, ImageDraw
img = Image.open('input.jpg').resize((200, 200))
```

# 111. scipy stats 统计分布
使用 `scipy.stats` 生成正