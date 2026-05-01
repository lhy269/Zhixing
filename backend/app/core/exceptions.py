"""
知行工作台自定义异常模块

定义业务异常基类和常用异常。
"""

from fastapi import HTTPException, status


class ZhixingException(Exception):
    """知行工作台业务异常基类"""

    def __init__(self, message: str, code: str = "UNKNOWN_ERROR"):
        self.message = message
        self.code = code
        super().__init__(message)


class NotFoundException(ZhixingException):
    """资源未找到异常"""

    def __init__(self, resource: str, resource_id: str):
        message = f"{resource} not found: {resource_id}"
        super().__init__(message, code="NOT_FOUND")


class ValidationException(ZhixingException):
    """数据验证异常"""

    def __init__(self, message: str):
        super().__init__(message, code="VALIDATION_ERROR")


class LLMException(ZhixingException):
    """LLM API 调用异常"""

    def __init__(self, message: str):
        super().__init__(message, code="LLM_ERROR")


class DatabaseException(ZhixingException):
    """数据库操作异常"""

    def __init__(self, message: str):
        super().__init__(message, code="DATABASE_ERROR")


def not_found_exception(resource: str, resource_id: str) -> HTTPException:
    """创建 404 HTTP 异常"""
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"{resource} not found: {resource_id}"
    )


def validation_exception(message: str) -> HTTPException:
    """创建 422 HTTP 异常"""
    return HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail=message
    )


def internal_exception(message: str = "Internal server error") -> HTTPException:
    """创建 500 HTTP 异常"""
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=message
    )
