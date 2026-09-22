import sqlite3

conn = sqlite3.connect("app.db")
cursor = conn.cursor()

# Ruta desde la raíz del proyecto
with open("data_dummy.sql", "r", encoding="utf-8") as f:
    sql_script = f.read()

cursor.executescript(sql_script)
conn.commit()
conn.close()

print("¡Datos cargados con éxito en app.db!")