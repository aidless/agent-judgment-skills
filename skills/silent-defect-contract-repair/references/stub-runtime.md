# 装不上依赖时：桩运行时执行

> **加载时机**：目标运行时装不上（无 root / 代理阻断 / 不在包索引里），需要验证生成代码是否调用了正确的 API 时。
> **常驻判据**：SKILL.md 已保留「路径 B 比路径 A 强得多」与 stub 的效力边界。本文件补全桩的实现方式、四类踩坑、以及两路径的比较。

## 两条替代路径

目标运行时装不上是常态。此时有两条替代路径，**第二条比第一条强得多**：

### 路径 A：查证官方来源（把「我猜的」升级为「有出处的」）

- 官方 Wiki 的 Scripting 小节、官方论坛的可运行代码片段、仓库内既有的正确用例
- **至少两处独立来源互相印证再采信**

### 路径 B：桩运行时执行

把目标模块替换成记录桩，然后**真正 exec 生成的代码**：

```python
def run_macro(source):
    saved = {n: sys.modules.get(n) for n in STUB_MODULES}
    sys.modules.update(STUB_MODULES)
    try:
        glb = {"__name__": "__main__"}
        exec(compile(source, "<generated-macro>", "exec"), glb)
        return glb
    finally:
        for n, m in saved.items():
            ...restore...
```

## 桩要做三件事

- `__setattr__` 记录所有属性写入（能发现「设了一个不存在的属性」）
- 方法调用记录参数（能发现签名不匹配）
- 按 type_id 分派正确的桩类（`Body.newObject` 与 `document.addObject` 都要走同一工厂）

## stub 的边界必须说清

它验证 **API 契约**，不验证**业务语义**。

FreeCAD 的 `Shape` 被桩成 `isValid()` 恒 True，所以它**不可能**发现几何无效、recompute 失败、拓扑错误。这类只能靠真运行时，验证不到就如实说验证不到。

## 踩坑提示（都在真实项目里发生过）

- `__setattr__` 里写 `self._x = ...` 会在 `_x` 存在前递归爆掉 → 用 `object.__setattr__` 初始化
- 桩对象要先定义所有「真实对象一定有的属性」（`Placement`、`Shape`、`Base`），否则误报
- 分派工厂要统一，否则 `doc.addObject` 和 `body.newObject` 会返回不同类
- `edges = "all"` 这类**字符串哨兵值**当真列表遍历 → `int("a")` 崩

## 与文本断言的关系

桩执行比文本断言强一个量级：文本断言只能证明「某个字符串出现了」，桩执行能证明「这条调用链被走通了、传进去的参数是这个」。

但两者都不等于业务正确。交付时按 SKILL.md 的证据分级（E0–E5）标注，桩执行通常落在 E3–E4，达不到 E5。
