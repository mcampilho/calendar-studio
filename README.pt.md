# calendar-studio

Crie calendários gregorianos ilustrados numa aplicação de ambiente de trabalho ou no browser local. Exporte para PDF, tabelas editáveis em Word ou folhas editáveis em Excel.

Usa o [editor no GitHub Pages](https://mcampilho.github.io/calendar-studio/) para criar um calendário diretamente no navegador. A primeira visita descarrega o motor Python e os respetivos pacotes. Os temas personalizados são guardados no navegador e os ficheiros importados são processados localmente. O editor alojado usa fontes DejaVu em substituição das fontes da versão desktop.

Abre o editor em [Português](https://mcampilho.github.io/calendar-studio/pt/) · [English](https://mcampilho.github.io/calendar-studio/en/) · [Español](https://mcampilho.github.io/calendar-studio/es/) · [Français](https://mcampilho.github.io/calendar-studio/fr/) · [Deutsch](https://mcampilho.github.io/calendar-studio/de/) · [Italiano](https://mcampilho.github.io/calendar-studio/it/). O endereço principal segue o idioma do navegador.

![Três formatos de calendário com ilustrações Art Déco, de arte japonesa e de arte barroca](docs/images/calendar-layouts.pt.jpg)

Da esquerda para a direita, um calendário anual Art Déco, um calendário mensal de arte japonesa e tiras ilustradas barrocas.

## Começar

No Windows, abra **Open Desktop.cmd** ou **Open in Browser.cmd**. A primeira execução cria um ambiente virtual e instala as dependências. É necessário Python 3.11 ou posterior. A edição web abre em `http://127.0.0.1:8765/` e funciona no seu computador. Mantenha a janela do iniciador aberta enquanto a usa.

No Windows ou Linux, instale os requisitos num ambiente virtual e execute:

```sh
python -m pip install -r requirements.txt
python calendar_studio.py
python web_studio.py
```

A edição de ambiente de trabalho também precisa de Tkinter. Em várias distribuições Linux, está disponível no pacote `python3-tk`.

### Executável Windows

Descarregue `Calendar-Studio-Windows-x64.zip` na página [Releases](https://github.com/mcampilho/calendar-studio/releases), descompacte a pasta e abra `Calendar-Studio-Windows-x64.exe` no Windows de 64 bits. Mantenha o executável junto da pasta `_internal`. Inclui Python, a interface desktop e as ilustrações de origem. O executável guarda os temas personalizados em `%LOCALAPPDATA%/Calendar Studio`. Para o compilar no Windows, instale os requisitos do projeto e `PyInstaller==6.22.3` e execute `python build_windows.py`. O ficheiro é criado em `dist/`.

## Idioma e aparência

```sh
python calendar_studio.py --ui-language pt-PT --appearance dark
python web_studio.py --ui-language en --appearance light
```

As duas interfaces estão disponíveis em português, inglês, espanhol, francês, alemão e italiano. Por omissão, a aplicação usa o idioma do sistema, com inglês como alternativa para idiomas fora da lista. O idioma do calendário é uma escolha independente.

A aparência predefinida é `system`. A edição de ambiente de trabalho lê a preferência de aplicações do Windows ou a definição do ambiente Linux quando disponível. A edição web segue a preferência de sistema comunicada pelo browser. Use o botão com a lua ou o sol para alternar durante a sessão. As opções são `system`, `light` e `dark`. A aparência da interface preserva as cores escolhidas no tema do calendário.

O iniciador de browser também aceita `--port 8766` e `--no-browser`.

## Exportar pela linha de comandos

Indique `--output` para gerar o calendário sem abrir a interface. O formato é deduzido de `.pdf`, `.docx` ou `.xlsx`. Também pode indicar `--format pdf`, `--format word` ou `--format excel`. Use `--force` se pretender substituir um ficheiro existente.

```powershell
python calendar_studio.py --year 2027 --country PT --region Lisboa --calendar-language pt --layout annual-3 --theme woodland --moon --seasons --details-format category --output calendario.pdf
.\Calendar-Studio-Windows-x64.exe --year 2027 --layout monthly --no-holidays --output calendario.xlsx
```

Use `--help` para ver os parâmetros e `--list layouts`, `--list themes`, `--list presets` ou `--country PT --list regions` para consultar os valores. O idioma do calendário é independente de `--ui-language`.

Pode escolher papel, orientação, primeiro dia da semana, título e composição. Controle os feriados, dias de substituição, fases da Lua, estações e páginas de detalhes com cada opção e a sua forma negativa, como `--no-details`. Importe ficheiros com `--cover "capa.jpg"`, `--photo "1=janeiro.jpg"` e `--holidays-csv feriados.csv`. Use `--focus 1=0.25,0.40` para um mês ou `--focus cover=0.5,0.4` para a capa. Para afinar o estilo, use `--font`, `--shape`, `--color background=FFF5ED`, `--month-color 1=FFDFAA` ou `--style ficheiro.json`.

O mesmo executável abre a interface ao ser iniciado sem opções de exportação. Execute-o num terminal para ver as mensagens e o código de saída.

## Temas e modelos

Combine 33 temas com nove modelos, incluindo cartazes anuais, agendas mensais, tiras ilustradas e etiquetas para recortar. Trinta temas incluem ilustrações mensais originais. O [catálogo de arte sazonal](ART-COLLECTIONS.pt.md) lista as 23 novas coleções e a referência de cada mês. Pode importar uma capa e imagens individuais para os meses.

Em **Editar tema**, escolha a fonte, forma e cores do fundo, títulos, dias, contornos, feriados e dos 12 meses. Aplique as alterações à sessão, grave por cima do tema selecionado ou guarde como um novo tema. As duas edições partilham o ficheiro local `user-themes.json`.

Para remover um tema personalizado, selecione-o e escolha **Editar tema → Apagar tema…**. Se tiver guardado alterações sobre um tema incluído, **Repor tema original…** remove essas alterações. O ficheiro JSON dos temas e a pasta `user-theme-art/` estão excluídos pelo `.gitignore`.

A pré-visualização e o PDF recortam as imagens pelo contorno superior dos círculos e dos hexágonos. Word e Excel usam grelhas retangulares para manter as datas editáveis.

Use **Ponto de foco** para escolher a capa ou um mês e clicar no motivo que quer manter visível. Funciona nas ilustrações incluídas e nas imagens importadas. O ponto escolhido é usado na pré-visualização e nas exportações da sessão. **Repor foco** volta ao recorte original.

Nas versões desktop e web local, abra **Editar tema → Imagens dos meses** para escolher uma imagem e um ponto de foco para cada mês. As pré-visualizações mostram os recortes horizontal e vertical. A pré-visualização do calendário acompanha as alterações ao estilo, às imagens e aos pontos de foco antes de guardar. Desmarque a opção de usar a coleção para criar um tema só com as suas imagens e guarde-o como novo ou atualiza o tema escolhido. Ao copiar os seus temas, mantenha a pasta `user-theme-art/` junto de `user-themes.json`.

## Feriados e CSV

Use as opções independentes para mostrar os feriados, as quatro fases principais da Lua, o início astronómico das estações e as páginas de detalhes. Pode reunir os eventos por ordem de data ou separá-los em listas de feriados, fases da Lua e estações. No Excel, cada lista fica numa folha própria. Os dados astronómicos usam UTC e estão disponíveis de 1700 a 2200. Os equinócios e solstícios são identificados pelo mês, com nomes válidos nos dois hemisférios. As horas são aproximadas e apresentadas ao minuto.

O calendário gregoriano proléptico aceita anos de 1 a 9999. A cobertura automática dos feriados depende do país, região e ano na biblioteca [python-holidays](https://holidays.readthedocs.io/). Importe um CSV em UTF-8 para acrescentar feriados locais ou substituir o nome de uma data.

```csv
data;nome
2027-06-13;Santo António — Lisboa
```

Use uma vírgula ou um ponto e vírgula entre as colunas. Só são importadas datas do ano escolhido. Em caso de repetição, prevalece a última linha.

[English documentation](README.md)

## Licença

Os ficheiros do projeto estão disponíveis sob a [licença MIT](LICENSE). As [fontes DejaVu](browser/fonts/LICENSE_DEJAVU) incluídas têm licença própria.
