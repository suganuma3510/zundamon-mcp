# ずんだもん MCP サーバー

ずんだもんの音声でテキスト読み上げ機能を提供する Model Context Protocol（MCP）サーバーです。AI アシスタントがずんだもんの声でテキストを読み上げることができます。

## 前提条件

- macOS（`afplay`による音声再生のため）
- VOICEVOX エンジンが`localhost:50021`で動作していること
    - [VOICEVOX](https://voicevox.hiroshiba.jp/)
    - [VOICEVOX ENGINE](https://github.com/VOICEVOX/voicevox_engine)

## セットアップ

### リポジトリのクローンと依存関係のインストール

```bash
git clone https://github.com/suganuma3510/zundamon-mcp.git
cd zundamon-mcp
uv sync
```

## VOICEVOX 設定

### 方法 1: VOICEVOX アプリケーション（推奨）

1. [VOICEVOX](https://voicevox.hiroshiba.jp/)をダウンロードしてインストール
2. VOICEVOX アプリケーションを起動
3. デフォルトポート`localhost:50021`で動作していることを確認

### 方法 2: VOICEVOX ENGINE（Docker を使用する場合）

軽量でサーバー用途に適したコマンドライン版の VOICEVOX ENGINE を使用することもできます。

```bash
# VOICEVOX ENGINEをDockerで起動
docker run --rm -it -p 50021:50021 voicevox/voicevox_engine:latest
```

## 使用方法

### MCP サーバーとして

MCP クライアント設定（例：Claude Desktop）に追加：

```json
{
  "mcpServers": {
    "zundamon": {
      "command": "uv",
      "args": ["--directory", "/path/to/zundamon-mcp", "run", "server.py"],
      "env": {
        "VOICEVOX_URL": "http://localhost:50021"
      }
    }
  }
}
```

**注意**: `"/path/to/zundamon-mcp"`は実際の zundamon-mcp プロジェクトディレクトリのパスに変更してください。

### 利用可能なツール

#### `speak_text`

テキストをずんだもんの声で読み上げます。

**パラメータ:**

- `text` (文字列, 必須): 読み上げるテキスト
- `speaker` (整数, オプション): 話者 ID（デフォルト: 1）
- `speedScale` (浮動小数点, オプション): 音声速度倍率（デフォルト: 1.0）

#### `get_zundamon_styles`

利用可能なずんだもんの話し方スタイル一覧を取得します。

**戻り値:**

- ずんだもんのスタイル一覧（ID と名前を含む）

## ライセンス

このプロジェクトは MIT ライセンスの下で公開されています。

## 謝辞

- 優秀なテキスト読み上げエンジンを提供する[VOICEVOX](https://voicevox.hiroshiba.jp/)と[ずんだもん](https://voicevox.hiroshiba.jp/product/zundamon/)
- Anthropic による Model Context Protocol
