# -*- coding: utf-8 -*-
"""格式化输出工具"""


def format_duration(seconds) -> str:
    if seconds is None or seconds == 'N/A' or seconds == '':
        return '未知'
    try:
        sec = float(seconds)
        h = int(sec // 3600)
        m = int((sec % 3600) // 60)
        s = int(sec % 60)
        if h > 0:
            return f"{h:02d}:{m:02d}:{s:02d}"
        return f"{m:02d}:{s:02d}"
    except Exception:
        return str(seconds)


def format_metadata(data: dict) -> str:
    if data.get("错误"):
        return f"获取元数据失败: {data['错误']}"
    lines = []
    fmt = data.get('format', {})
    lines.append(f"文件格式: {fmt.get('format_name', '未知')}")
    lines.append(f"文件大小: {fmt.get('size', '未知')} 字节")
    lines.append(f"时长: {format_duration(fmt.get('duration', '未知'))}")
    lines.append(f"比特率: {fmt.get('bit_rate', '未知')} bps")
    for idx, stream in enumerate(data.get('streams', [])):
        codec_type = stream.get('codec_type', '未知')
        lines.append(f"\n--- 流 {idx + 1} ({codec_type}) ---")
        if codec_type == 'video':
            lines.append(f"  编码: {stream.get('codec_name', '未知')}")
            lines.append(f"  分辨率: {stream.get('width', '?')}x{stream.get('height', '?')}")
            lines.append(f"  帧率: {stream.get('r_frame_rate', '?')}")
            lines.append(f"  像素格式: {stream.get('pix_fmt', '?')}")
        elif codec_type == 'audio':
            lines.append(f"  编码: {stream.get('codec_name', '未知')}")
            lines.append(f"  采样率: {stream.get('sample_rate', '?')} Hz")
            lines.append(f"  声道: {stream.get('channels', '?')}")
            lines.append(f"  比特率: {stream.get('bit_rate', '?')} bps")
        else:
            lines.append(f"  编码: {stream.get('codec_name', '未知')}")
    return "\n".join(lines)
