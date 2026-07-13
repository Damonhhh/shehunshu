# Routes and Common Brain adapter

## Four routes

- `knowledge`：生成可复用知识资产。默认 route。
- `skill`：生成并测试 Codex skill pack。
- `both`：分别交付知识资产与 skill pack，各自维护状态。
- `archive`：保存证据和最小索引，不继续蒸馏。

“蒸馏”“整理成长内容”“沉淀这份材料”等泛化请求一律走 `knowledge`。只有用户明确说“做成 skill”“生成技能包”或同义表达时才走 `skill`；明确要求两者才走 `both`。

## Common Brain identity

写入 Common Brain 的对象至少携带：

```yaml
identity:
  asset_id: stable-id
  source_id: source-stable-id
  source_fingerprint: sha256
  route: knowledge
  project_context: optional-project-id
  created_at: ISO-8601
  updated_at: ISO-8601
```

只有配置的 `asset_writer` 可以创建或更新 card。技能本体不直接拼接 Obsidian 页面，也不绕开 writer 修改索引。

## Lifecycle

Common Brain 生命周期为：

`raw_input -> identified -> distilled -> invoked -> archived`

安装一个生成技能不等于 `invoked`。只有它在具体项目中被实际调用，并留下调用记录后，才进入 `invoked`。本地管线状态与 Common Brain 生命周期是两层状态，不能互相推断。

没有 Common Brain 配置时，四种 route 仍可在输出目录中完成；省略 card 写入即可。
