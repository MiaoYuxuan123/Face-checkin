"""Create the cloud face set once before accepting registrations."""

from huaweicloudsdkcore.exceptions import exceptions

from backend.faces import HuaweiFaces


if __name__ == "__main__":
    service = HuaweiFaces()
    try:
        service.create_face_set()
    except exceptions.ClientRequestException as error:
        if error.error_code == "FRS.0020":
            raise SystemExit("当前区域或账号尚未开通人脸搜索 V2。请在华为云 FRS 控制台开通后重试，并确认区域与 config.local.ini 一致。") from None
        if error.error_code == "FRS.0301":
            print(f"FRS 人脸库已存在：{service.face_set_name}，可直接启动服务。")
        else:
            raise SystemExit(f"创建人脸库失败：{error.error_code}，{error.error_msg}") from None
    else:
        print(f"FRS 人脸库已创建：{service.face_set_name}")
