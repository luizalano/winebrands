import wx
import pandas as pd
import psycopg2

# Configuração da conexão com PostgreSQL
conn = psycopg2.connect(
    dbname="winebrands",
    user="postgres",
    password="seriate",
    host="localhost",
    port="5432"
)
cursor = conn.cursor()

class ImportFrame(wx.Frame):
    def __init__(self):
        super().__init__(None, title="Importa planilha diária de estoque ", size=(500, 200))
        panel = wx.Panel(self)

        btn = wx.Button(panel, label="Selecionar arquivo Excel")
        btn.Bind(wx.EVT_BUTTON, self.on_open)

        sizer = wx.BoxSizer(wx.VERTICAL)
        sizer.Add(btn, 0, wx.ALL | wx.CENTER, 20)
        panel.SetSizer(sizer)

    def on_open(self, event):
        with wx.FileDialog(self, "Escolha o arquivo Excel",
                           defaultDir=r"C:\Users\luiza\OneDrive\Documentos\Eno Negócio\Winebrands",
                           wildcard="Excel files (*.xlsx)|*.xlsx",
                           style=wx.FD_OPEN | wx.FD_FILE_MUST_EXIST) as dlg:
            if dlg.ShowModal() == wx.ID_CANCEL:
                return
            path = dlg.GetPath()
            self.importar(path)

    def importar(self, path):
        # --- Importar catálogo ---
        df_catalogo = pd.read_excel(path, sheet_name="CADASTRO DE PRODUTOS", header=1)
        for _, row in df_catalogo.iterrows():
            concatenado = row["CODIGO CONCATENADO"]
            descricao   = row["DESCRIÇÃO PRODUTO"]
            produtor    = row["PRODUTOR"]
            tipo        = row["TIPO"]
            pais        = row["PAÍS"]
            volume      = row["VOLUME"]
            status      = row["STATUS"]

            try:
                cursor.execute("""
                    INSERT INTO catalogo (concatenado, descricao, produtor, tipo, pais, volume, status)
                    VALUES (%s,%s,%s,%s,%s,%s,%s)
                """, (concatenado, descricao, produtor, tipo, pais, volume, status))
            except psycopg2.errors.UniqueViolation:
                conn.rollback()
                cursor.execute("""
                    UPDATE catalogo
                    SET descricao=%s, produtor=%s, tipo=%s, pais=%s, volume=%s, status=%s
                    WHERE concatenado=%s
                """, (descricao, produtor, tipo, pais, volume, status, concatenado))
            conn.commit()

        # --- Importar rótulo ---
        cursor.execute("UPDATE rotulo SET campanha = 0;")
        conn.commit()

        df_rotulo = pd.read_excel(path, sheet_name="ESTOQUE SP", header=0)
        for _, row in df_rotulo.iterrows():
            codigo      = row["Código"]
            concatenado = row["Concatenado"]
            preco       = row["PREÇO O.E"]
            nomevinho   = row["Descrição"]
            nomepais    = row["País"]

            # campanha: pega O ou P se numérico
            campanha = 0
            for col in ["CAMPANHA MÊS", "OPORTUNIDADES"]:
                val = row.get(col)
                if pd.notnull(val) and isinstance(val, (int, float)):
                    campanha = val
                    break

            if val > 0:
                a = 0
                
            try:
                cursor.execute("""
                    INSERT INTO rotulo (codigo, concatenado, preco, campanha)
                    VALUES (%s,%s,%s,%s)
                """, (codigo, concatenado, preco, campanha))

            except psycopg2.errors.UniqueViolation:
                # Já existe o código → faz update
                conn.rollback()
                cursor.execute("""
                    UPDATE rotulo
                    SET concatenado=%s, preco=%s, campanha=%s
                    WHERE codigo=%s
                """, (concatenado, preco, campanha, codigo))

            except psycopg2.errors.ForeignKeyViolation:
                # Não existe o concatenado em catalogo → cria tupla mínima
                conn.rollback()
                cursor.execute("""
                    INSERT INTO catalogo (concatenado, descricao, pais)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (concatenado) DO NOTHING
                """, (concatenado, nomevinho, nomepais))
                conn.commit()
                # Agora tenta novamente inserir o rótulo
                cursor.execute("""
                    INSERT INTO rotulo (codigo, concatenado, preco, campanha)
                    VALUES (%s,%s,%s,%s)
                    ON CONFLICT (codigo) DO UPDATE
                    SET concatenado=EXCLUDED.concatenado,
                        preco=EXCLUDED.preco,
                        campanha=EXCLUDED.campanha
                """, (codigo, concatenado, preco, campanha))

            conn.commit()


        wx.MessageBox("Importação concluída!", "Sucesso", wx.OK | wx.ICON_INFORMATION)


if __name__ == "__main__":
    app = wx.App(False)
    frame = ImportFrame()
    frame.Show()
    app.MainLoop()
