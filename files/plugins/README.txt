Pune aici configurarea pluginurilor, pe aceeasi structura ca pe server.

Exemplu: files/plugins/EssentialsX/config.yml  ->  /plugins/EssentialsX/config.yml

Apoi adaugi linia in files.json (sau lasi sync-ul automat sa se ocupe la push):
  "files/plugins/EssentialsX/config.yml": "/plugins/EssentialsX/config.yml"

Fisierele din /plugins/** provoaca restart automat dupa upload (vezi restart_when).
