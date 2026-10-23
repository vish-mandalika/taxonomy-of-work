import sys, duckdb

sql = sys.argv[1]
con = duckdb.connect("data/taxonomy.duckdb", read_only=True)
con.sql(sql).show(max_rows=200)