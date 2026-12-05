"""User-facing error messages deliberately exclude exception text and credentials."""

from .integration import IntegrationError
from .napcat import NapCatError
from .profile import CredentialStorageError
from .storage import StorageSecurityError


def friendly_error(exc: Exception) -> str:
    if isinstance(exc, CredentialStorageError):
        return "Windows 用户加密存储不可用，令牌没有保存。请在正常登录的个人 Windows 账户中运行；当前可先使用离线模式。"
    if isinstance(exc, StorageSecurityError):
        return "数据目录权限不安全或路径已变化。请使用个人私有目录；已有目录需按安全说明修复权限，不能继续读取。"
    if isinstance(exc, IntegrationError):
        messages = {
            "same_name_conflict": "Codex 已存在同名配置。为保护原配置，本次没有覆盖；请先核对已有 QQ Knowledge 接入。",
            "configuration_changed_manual_review": "Codex 的 QQ Knowledge 配置已被修改。请先核对并移除该条配置，再重试卸载。",
            "existing_skill_conflict": "已有不同内容的 qq-research Skill。本次未覆盖，请先备份并核对。",
            "codex_registration_failed": "Codex 注册命令未成功。请检查 Codex 安装与权限，原配置保持不变。",
            "configuration_changed_retry": "配置在操作期间发生变化。请关闭其他设置窗口后重试。",
        }
        return messages.get(str(exc), "Codex 接入未完成，已尝试回滚。请检查安装路径和配置权限。")
    if isinstance(exc, NapCatError):
        return "NapCat 未响应、令牌错误或接口返回不兼容。请确认服务仅监听本机、令牌正确；也可切换离线模式。"
    if isinstance(exc, PermissionError):
        return "尚未授权所选群，或没有文件访问权限。请确认授权复选框与群白名单。"
    if isinstance(exc, ValueError):
        return (
            "配置或文件格式不正确。请核对群号、模式、令牌和 HTTPS 域名；令牌无法解密时请重新输入。"
        )
    if isinstance(exc, OSError):
        return "文件操作失败。请检查路径、磁盘空间，并关闭占用文件的程序。"
    return "操作未完成。请使用“运行诊断”检查配置；不会在界面显示凭证或内部异常详情。"
