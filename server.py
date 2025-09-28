import httpx
import asyncio
import tempfile
import os
import subprocess
from typing import Dict, Any, Tuple, Optional, List
from contextlib import asynccontextmanager
from mcp.server.fastmcp import FastMCP

# VOICEVOX API設定
VOICEVOX_BASE_URL = os.getenv("VOICEVOX_URL", "http://localhost:50021")
DEFAULT_TIMEOUT = 30.0

# 入力検証設定
MAX_TEXT_LENGTH = 1000
MIN_TEXT_LENGTH = 1

# 音声再生設定
AFPLAY_TIMEOUT = 30
TEMP_FILE_SUFFIX = ".wav"

# エラータイプ定数
ERROR_TYPE_VALIDATION = "validation_error"
ERROR_TYPE_CONNECTION = "connection_error"
ERROR_TYPE_API = "api_error"
ERROR_TYPE_PLAYBACK = "playback_error"
ERROR_TYPE_SYSTEM = "system_error"
ERROR_TYPE_NOT_FOUND = "not_found"

mcp = FastMCP("zundamon-server")

class VoicevoxClient:
    """VOICEVOX API通信用の非同期HTTPクライアント"""
    
    def __init__(self, base_url: str = VOICEVOX_BASE_URL, timeout: float = DEFAULT_TIMEOUT):
        self.base_url = base_url
        self.timeout = timeout
        self._client: Optional[httpx.AsyncClient] = None
    
    @asynccontextmanager
    async def _get_client(self):
        """HTTPクライアントのコンテキストマネージャー"""
        if self._client is None:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                yield client
        else:
            yield self._client
    
    def _handle_http_exceptions(self, e: Exception) -> None:
        """
        HTTP例外を統一的に処理して適切な例外を再発生させる
        
        Args:
            e: 発生した例外
            
        Raises:
            httpx.ConnectError: 接続エラー
            httpx.TimeoutException: タイムアウトエラー
            httpx.HTTPStatusError: HTTPステータスエラー
        """
        if isinstance(e, httpx.ConnectError):
            raise httpx.ConnectError(f"{self.base_url}のVOICEVOXエンジンに接続できません")
        elif isinstance(e, httpx.TimeoutException):
            raise httpx.TimeoutException("VOICEVOXエンジンへのリクエストがタイムアウトしました")
        elif isinstance(e, httpx.HTTPStatusError):
            raise httpx.HTTPStatusError(
                f"VOICEVOX APIエラー: {e.response.status_code}",
                request=e.request,
                response=e.response
            )
        else:
            raise e
    
    async def create_audio_query(self, text: str, speaker: int = 1) -> Dict[str, Any]:
        """
        テキスト合成用のオーディオクエリを作成
        
        Args:
            text: 合成するテキスト
            speaker: 話者ID（デフォルト: 1）
            
        Returns:
            オーディオクエリオブジェクト
            
        Raises:
            httpx.ConnectError: VOICEVOXエンジンが利用できない場合
            httpx.TimeoutException: リクエストがタイムアウトした場合
            httpx.HTTPStatusError: APIがエラーステータスを返した場合
        """
        async with self._get_client() as client:
            try:
                response = await client.post(
                    f"{self.base_url}/audio_query",
                    params={"text": text, "speaker": speaker}
                )
                response.raise_for_status()
                return response.json()
            except (httpx.ConnectError, httpx.TimeoutException, httpx.HTTPStatusError) as e:
                self._handle_http_exceptions(e)
    
    async def synthesize_audio(self, query: Dict[str, Any], speaker: int = 1) -> bytes:
        """
        オーディオクエリから音声を合成
        
        Args:
            query: create_audio_queryから取得したオーディオクエリオブジェクト
            speaker: 話者ID（デフォルト: 1）
            
        Returns:
            バイト形式の音声データ
            
        Raises:
            httpx.ConnectError: VOICEVOXエンジンが利用できない場合
            httpx.TimeoutException: リクエストがタイムアウトした場合
            httpx.HTTPStatusError: APIがエラーステータスを返した場合
        """
        async with self._get_client() as client:
            try:
                response = await client.post(
                    f"{self.base_url}/synthesis",
                    params={"speaker": speaker},
                    json=query
                )
                response.raise_for_status()
                return response.content
            except (httpx.ConnectError, httpx.TimeoutException, httpx.HTTPStatusError) as e:
                self._handle_http_exceptions(e)
    
    async def get_speakers(self) -> List[Dict[str, Any]]:
        """
        利用可能な話者一覧を取得
        
        Returns:
            話者一覧のリスト
            
        Raises:
            httpx.ConnectError: VOICEVOXエンジンが利用できない場合
            httpx.TimeoutException: リクエストがタイムアウトした場合
            httpx.HTTPStatusError: APIがエラーステータスを返した場合
        """
        async with self._get_client() as client:
            try:
                response = await client.get(f"{self.base_url}/speakers")
                response.raise_for_status()
                return response.json()
            except (httpx.ConnectError, httpx.TimeoutException, httpx.HTTPStatusError) as e:
                self._handle_http_exceptions(e)

class ValidationError(Exception):
    """入力検証エラー用のカスタム例外"""
    def __init__(self, message: str, error_type: str = ERROR_TYPE_VALIDATION):
        self.message = message
        self.error_type = error_type
        super().__init__(self.message)

def validate_text_input(text: Any) -> Tuple[bool, str]:
    """
    音声合成用のテキスト入力を検証
    
    Args:
        text: 検証するテキスト入力
        
    Returns:
        (is_valid, error_message)のタプル
        
    Raises:
        ValidationError: 検証が失敗した場合
    """
    # テキストがNoneまたは文字列でないかチェック
    if text is None:
        raise ValidationError("テキスト入力はNoneにできません")
    
    if not isinstance(text, str):
        raise ValidationError("テキスト入力は文字列である必要があります")
    
    # 空のテキストをチェック
    if len(text.strip()) == 0:
        raise ValidationError("テキスト入力は空にできません")
    
    # テキスト長の制限をチェック
    if len(text) < MIN_TEXT_LENGTH:
        raise ValidationError(f"テキストは最低{MIN_TEXT_LENGTH}文字以上である必要があります")
    
    if len(text) > MAX_TEXT_LENGTH:
        raise ValidationError(f"テキストは{MAX_TEXT_LENGTH}文字以下である必要があります")
    
    return True, ""

def create_error_response(error_message: str, error_type: str) -> Dict[str, Any]:
    """
    標準化されたエラーレスポンスを作成
    
    Args:
        error_message: エラーメッセージ
        error_type: エラータイプ
        
    Returns:
        エラーレスポンスオブジェクト
    """
    return {
        "success": False,
        "error": error_message,
        "error_type": error_type
    }

def create_validation_error_response(error: ValidationError) -> Dict[str, Any]:
    """
    検証エラー用の標準化されたエラーレスポンスを作成
    
    Args:
        error: ValidationErrorインスタンス
        
    Returns:
        エラーレスポンスオブジェクト
    """
    return create_error_response(error.message, error.error_type)

def handle_voicevox_exceptions(e: Exception) -> Dict[str, Any]:
    """
    VOICEVOX API関連の例外を統一的に処理
    
    Args:
        e: 発生した例外
        
    Returns:
        エラーレスポンスオブジェクト
    """
    if isinstance(e, httpx.ConnectError):
        return create_error_response(
            "localhost:50021でVOICEVOXエンジンが利用できません",
            ERROR_TYPE_CONNECTION
        )
    elif isinstance(e, httpx.TimeoutException):
        return create_error_response(
            "リクエストタイムアウト",
            ERROR_TYPE_CONNECTION
        )
    elif isinstance(e, httpx.HTTPStatusError):
        return create_error_response(
            f"VOICEVOX APIエラー: {e.response.status_code}",
            ERROR_TYPE_API
        )
    else:
        return create_error_response(
            f"予期しないエラー: {str(e)}",
            ERROR_TYPE_API
        )



# VOICEVOXクライアントを初期化
voicevox_client = VoicevoxClient()


class AudioPlayer:
    """音声再生を担当するクラス"""
    
    @staticmethod
    def _save_audio_to_temp_file(audio_data: bytes) -> str:
        """音声データを一時ファイルに保存"""
        with tempfile.NamedTemporaryFile(suffix=TEMP_FILE_SUFFIX, delete=False) as temp_file:
            temp_file.write(audio_data)
            return temp_file.name
    
    @staticmethod
    def _cleanup_temp_file(file_path: str) -> None:
        """一時ファイルを削除"""
        if os.path.exists(file_path):
            try:
                os.unlink(file_path)
            except Exception:
                pass  # ファイル削除エラーは無視
    
    @staticmethod
    def _play_audio_file(file_path: str) -> Dict[str, Any]:
        """afplayコマンドで音声ファイルを再生"""
        try:
            result = subprocess.run(
                ["afplay", file_path],
                capture_output=True,
                text=True,
                timeout=AFPLAY_TIMEOUT
            )
            
            if result.returncode == 0:
                return {"success": True}
            else:
                return create_error_response(
                    f"afplayコマンドが失敗しました: {result.stderr}",
                    ERROR_TYPE_PLAYBACK
                )
                
        except subprocess.TimeoutExpired:
            return create_error_response(
                "音声再生がタイムアウトしました",
                ERROR_TYPE_PLAYBACK
            )
        except FileNotFoundError:
            return create_error_response(
                "afplayコマンドが見つかりません（macOS環境が必要です）",
                ERROR_TYPE_SYSTEM
            )
        except Exception as e:
            return create_error_response(
                f"音声再生エラー: {str(e)}",
                ERROR_TYPE_PLAYBACK
            )
    
    @classmethod
    def play_audio_data(cls, audio_data: bytes) -> Dict[str, Any]:
        """音声データを再生"""
        temp_file_path = None
        try:
            temp_file_path = cls._save_audio_to_temp_file(audio_data)
            return cls._play_audio_file(temp_file_path)
        finally:
            if temp_file_path:
                cls._cleanup_temp_file(temp_file_path)


def create_success_response(text: str, speaker: int, speed_scale: float) -> Dict[str, Any]:
    """成功レスポンスを作成"""
    return {
        "success": True,
        "message": f"テキスト「{text}」を正常に再生しました（話者ID: {speaker}, 速度: {speed_scale}）",
        "text": text,
        "speaker": speaker,
        "speedScale": speed_scale
    }


@mcp.tool()
async def speak_text(text: str, speaker: int = 1, speedScale: float = 1.0) -> Dict[str, Any]:
    """
    テキストを音声合成してmacOSのafplayコマンドで再生
    
    テキストを音声に変換し、一時ファイルに保存してafplayで再生します。
    再生後、一時ファイルは自動的に削除されます。
    
    Args:
        text: 読み上げるテキスト
        speaker: 話者ID（デフォルト: 1）
        speedScale: 音声の速度倍率（デフォルト: 1.0）
        
    Returns:
        再生結果またはエラー情報を含むレスポンスオブジェクト
    """
    try:
        # 入力テキストを検証
        validate_text_input(text)
        
        # 指定されたパラメータでオーディオクエリを作成
        query = await voicevox_client.create_audio_query(text, speaker=speaker)
        
        # 速度パラメータを適用
        query["speedScale"] = speedScale
        
        # 音声を合成
        audio_data = await voicevox_client.synthesize_audio(query, speaker=speaker)
        
        # 音声を再生
        play_result = AudioPlayer.play_audio_data(audio_data)
        
        if play_result["success"]:
            return create_success_response(text, speaker, speedScale)
        else:
            return play_result
        
    except ValidationError as e:
        return create_validation_error_response(e)
    except (httpx.ConnectError, httpx.TimeoutException, httpx.HTTPStatusError, Exception) as e:
        return handle_voicevox_exceptions(e)

def find_speaker_by_name(speakers_data: List[Dict[str, Any]], speaker_name: str) -> Optional[Dict[str, Any]]:
    """話者名で話者を検索"""
    for speaker in speakers_data:
        if speaker.get("name") == speaker_name:
            return speaker
    return None


@mcp.tool()
async def get_zundamon_styles() -> Dict[str, Any]:
    """
    ずんだもんの喋り方（スタイル）一覧を取得
    
    VOICEVOX APIから話者一覧を取得し、ずんだもんのスタイル情報を抽出して返します
    
    Returns:
        ずんだもんのスタイル名や話者IDを含むスタイル一覧またはエラー情報のレスポンスオブジェクト
    """
    try:
        # 話者一覧を取得
        speakers_data = await voicevox_client.get_speakers()
        
        # ずんだもんを検索
        zundamon_speaker = find_speaker_by_name(speakers_data, "ずんだもん")
        
        if zundamon_speaker is None:
            return create_error_response(
                "ずんだもんが見つかりませんでした",
                ERROR_TYPE_NOT_FOUND
            )
        
        # ずんだもんのスタイル情報を抽出
        styles = zundamon_speaker.get("styles", [])
        
        return {
            "success": True,
            "speaker_name": "ずんだもん",
            "styles": styles,
            "total_styles": len(styles)
        }
        
    except (httpx.ConnectError, httpx.TimeoutException, httpx.HTTPStatusError, Exception) as e:
        return handle_voicevox_exceptions(e)

# 実行処理
if __name__ == "__main__":
    mcp.run(transport="stdio")