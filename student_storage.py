"""JSON 文件的进程间锁、读取与原子写入。"""

import errno
import json
import os
from contextlib import contextmanager
from tempfile import NamedTemporaryFile
from time import monotonic, sleep

if os.name == "nt":
    import msvcrt
else:
    import fcntl


class DataError(Exception):
    """无法安全读取或写入学生数据。"""


def _acquire(lock):
    if os.name != "nt":
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        return

    lock.seek(0)
    deadline = monotonic() + 10
    while True:
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            return
        except OSError as exc:
            if exc.errno not in (errno.EACCES, errno.EAGAIN) or monotonic() >= deadline:
                raise
            sleep(0.01)


@contextmanager
def data_lock(path):
    """所有读写使用同一个锁文件，替换 JSON 时也能保持锁定。"""
    lock_path = path.with_name(path.name + ".lock")
    try:
        with lock_path.open("a+b") as lock:
            _acquire(lock)
            # 关闭文件句柄时释放锁。保留锁文件供其他进程继续使用。
            yield
    except OSError as exc:
        raise DataError(f"无法访问数据文件或获取锁：{path}") from exc


def read_document(path):
    try:
        with path.open(encoding="utf-8") as source:
            return json.load(source)
    except FileNotFoundError:
        return []
    except (ValueError, RecursionError) as exc:
        raise DataError(f"数据文件无法解析：{path}。请备份并修复后重试。") from exc
    except OSError as exc:
        raise DataError(f"无法读取数据文件：{path}") from exc


@contextmanager
def atomic_text_file(path, encoding):
    """先完整写入同目录的临时文件，再替换目标。"""
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding=encoding, newline="", dir=path.parent,
            prefix=f".{path.name}.", suffix=".tmp", delete=False,
        ) as output:
            temporary = output.name
            yield output
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            try:
                os.unlink(temporary)
            except FileNotFoundError:
                pass
