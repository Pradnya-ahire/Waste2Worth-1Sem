import pymysql

# Pure-python MySQL driver (no C compiler needed on Windows/Mac/Linux)
pymysql.version_info = (2, 2, 1, "final", 0)
pymysql.install_as_MySQLdb()
