"""Write generated workbooks with untrusted text as literal strings."""
def save_literal_workbook(wb, stream):
    for sheet in wb.worksheets:
        for row in sheet.iter_rows():
            for cell in row:
                if cell.data_type in ("f", "e") and isinstance(cell.value, str):
                    cell.data_type = "s"
    wb.save(stream)
