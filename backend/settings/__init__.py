from datetime import timedelta

DB_URI="mysql+aiomysql://用户名:密码@127.0.0.1:3306/数据库名?charset=utf8"
# 邮箱相关配置
MAIL_USERNAME="邮箱"
MAIL_PASSWORD="hkvfrsjxipuojbbi"
MAIL_FROM="邮箱名"
MAIL_PORT=587
MAIL_SERVER="smtp.qq.com"
MAIL_FROM_NAME="知了课堂"
MAIL_STARTTLS=True
MAIL_SSL_TLS=False
JWT_SECRET_KEY = "asdfg"
JWT_ACCESS_TOKEN_EXPIRES = timedelta(days=15)
JWT_REFRESH_TOKEN_EXPIRES = timedelta(days=30)