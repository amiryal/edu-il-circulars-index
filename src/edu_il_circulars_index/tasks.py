import json
import re
import subprocess
from contextlib import contextmanager, nullcontext
from importlib import resources
from pathlib import Path
from typing import cast

import bs4
import luigi
import luigi.util
import openpyxl
import requests


class _dictbuilder(dict):
    def __getitem__(self, subscript):
        try:
            return super().__getitem__(subscript)
        except KeyError:
            digt = self.__class__()
            self[subscript] = digt
            return digt


class _html5builder(bs4.BeautifulSoup):
    def __init__(self):
        super().__init__()
        self._current_node = self
        self.append(bs4.Doctype("html"))

    @contextmanager
    def with_node(self, node):
        save_node, self._current_node = self._current_node, node
        yield
        self._current_node = save_node

    def element(self, tag, data: str | None = None, /, **attrs):
        node = self.new_tag(tag, **attrs)
        self._current_node.append(node)
        if data is not None:
            node.string = data
            return nullcontext()
        else:
            return self.with_node(node)


class SourceTask(luigi.Task):
    def output(self) -> luigi.LocalTarget:
        return luigi.LocalTarget("output/source.html")

    def run(self):
        response = requests.get("https://apps.education.gov.il/mankal/EtzNosim.aspx")
        result = response.text
        try:
            response.raise_for_status()
        except requests.HTTPError:
            raise RuntimeError(result)
        Path(self.output().path).parent.mkdir(exist_ok=True)
        with open(self.output().path, "w") as f:
            f.write(result)


@luigi.util.requires(SourceTask)
class TopicsTask(luigi.Task):
    def output(self) -> luigi.LocalTarget:
        return luigi.LocalTarget("output/topics.json")

    def run(self):
        with self.input().open("r") as f:
            soup = bs4.BeautifulSoup(f, "html.parser")
        nose_click_rx = re.compile(r"javascript:NoseClick\((?P<number>\d+)\)")
        load_data_rx = re.compile(
            r"javascript:load_Data\((?P<number>\d+),(?P<subnumber>\d+)\)"
        )

        topics = _dictbuilder()
        for tag in soup.find_all(["a", "h3"]):
            if (
                tag.name == "a"
                and "onclick" in tag.attrs
                and (
                    re_match := nose_click_rx.search(
                        cast(str, tag.attrs.get("onclick", ""))
                    )
                )
            ):
                topics[re_match["number"]]["title"] = " ".join(tag.stripped_strings)
            if (
                tag.name == "h3"
                and "onclick" in tag.attrs
                and (
                    re_match := load_data_rx.search(
                        cast(str, tag.attrs.get("onclick", ""))
                    )
                )
            ):
                topics[re_match["number"]]["subtopics"][re_match["subnumber"]][
                    "title"
                ] = " ".join(tag.stripped_strings)
                topics[re_match["number"]]["subtopics"][re_match["subnumber"]][
                    "items"
                ] = self.subtopic_items(re_match["number"], re_match["subnumber"])
        with open(self.output().path, "w") as f:
            f.write(json.dumps(topics, ensure_ascii=False))

    @staticmethod
    def subtopic_items(number, subnumber):
        response = requests.post(
            url="https://apps.education.gov.il/mankal/ajaxservices.asmx/GetHanchayotLeEtzNosim",
            json={"nose": int(number), "tatNose": int(subnumber)},
        )
        result = response.json()
        try:
            response.raise_for_status()
        except requests.HTTPError:
            raise RuntimeError(result)
        return result["d"]


class Source2013Task(luigi.Task):
    def output(self) -> luigi.LocalTarget:
        return luigi.LocalTarget("output/source2013.xlsx")

    def run(self):
        response = requests.get(
            "https://meyda.education.gov.il/files/hozermankal/valid1998-2013.xlsx"
        )
        result = response.content
        try:
            response.raise_for_status()
        except requests.HTTPError:
            raise RuntimeError(result.decode(errors="replace"))
        Path(self.output().path).parent.mkdir(exist_ok=True)
        with open(self.output().path, "wb") as f:
            f.write(result)


@luigi.util.requires(Source2013Task)
class Topics2013Task(luigi.Task):
    def output(self) -> luigi.LocalTarget:
        return luigi.LocalTarget("output/topics2013.json")

    def run(self):
        workbook = openpyxl.load_workbook(self.input().path)
        topics2013 = _dictbuilder()
        for topic_title in workbook.sheetnames:
            sheet = workbook[topic_title]
            topics2013[topic_title] = []
            for row in sheet.iter_rows():
                if row[1].hyperlink:
                    topics2013[topic_title].append(
                        {
                            "circular": row[0].value,
                            "section": row[1].value,
                            "url": row[1].hyperlink.target,
                            "title": row[2].value,
                            "type": row[3].value,
                        }
                    )
        with open(self.output().path, "w") as f:
            f.write(json.dumps(topics2013, ensure_ascii=False))


class Source1998Task(luigi.Task):
    def output(self) -> luigi.LocalTarget:
        return luigi.LocalTarget("output/source1998.xlsx")

    def run(self):
        response = requests.get(
            "https://meyda.education.gov.il/files/hozermankal/valid-until1998.xlsx"
        )
        result = response.content
        try:
            response.raise_for_status()
        except requests.HTTPError:
            raise RuntimeError(result.decode(errors="replace"))
        Path(self.output().path).parent.mkdir(exist_ok=True)
        with open(self.output().path, "wb") as f:
            f.write(result)


@luigi.util.requires(Source1998Task)
class Topics1998Task(luigi.Task):
    def output(self) -> luigi.LocalTarget:
        return luigi.LocalTarget("output/topics1998.json")

    def run(self):
        workbook = openpyxl.load_workbook(self.input().path)
        topics1998 = _dictbuilder()
        for topic_title in workbook.sheetnames:
            sheet = workbook[topic_title]
            topics1998[topic_title] = []
            for row in sheet.iter_rows():
                if row[1].hyperlink:
                    topics1998[topic_title].append(
                        {
                            "circular": row[0].value,
                            "section": str(row[1].value),
                            "url": row[1].hyperlink.target,
                            "title": row[2].value,
                            "remarks": [cell.value for cell in row[3:] if cell.value],
                        }
                    )
        with open(self.output().path, "w") as f:
            f.write(json.dumps(topics1998, ensure_ascii=False))


@luigi.util.requires(TopicsTask, Topics2013Task, Topics1998Task)
class IndexTask(luigi.Task):
    def output(self) -> luigi.LocalTarget:
        return luigi.LocalTarget("output/index.html")

    def run(self):
        with self.input()[0].open("r") as f:
            topics = json.load(f)
        with self.input()[1].open("r") as f:
            topics2013 = json.load(f)
        with self.input()[2].open("r") as f:
            topics1998 = json.load(f)
        hb = _html5builder()
        with hb.element("html"):
            with hb.element("head"):
                hb.element("title", "חוזרי מנכ״ל משרד החינוך")
                hb.element(
                    "style",
                    resources.files()
                    .joinpath("resources", "style_table.css")
                    .read_text(),
                )
            with hb.element("body", dir="auto"), hb.element("table", id="data-table"):
                hb.element("input", id="filter", type="search", placeholder="סינון…")
                with hb.element("thead"), hb.element("tr"):
                    hb.element("th", "מס׳ סידורי")
                    hb.element("th", "תאריך פירסום")
                    hb.element("th", "סוג")
                    hb.element("th", "נושא")
                    hb.element("th", "תת־נושא/סעיף")
                    hb.element("th", "שם")
                with hb.element("tbody"):
                    for topic in topics.values():
                        for subtopic in topic["subtopics"].values():
                            for item in subtopic["items"]:
                                with hb.element("tr"):
                                    hb.element("td", item["SugSiduri"])
                                    date = "-".join(
                                        reversed(item["TaarichPirsum"].split("."))
                                    )
                                    hb.element("td", date)
                                    hb.element("td", item["sug"])
                                    hb.element("td", topic["title"])
                                    hb.element("td", subtopic["title"])
                                    with hb.element("td"):
                                        url = f"https://apps.education.gov.il/mankal/{item['url'].removeprefix('./')}"
                                        hb.element("a", item["Shem"], href=url)
                    for topic_title, items in topics2013.items():
                        for item in items:
                            with hb.element("tr"):
                                hb.element("td", item["circular"])
                                hb.element("td", "1998–2013")
                                hb.element("td", item["type"])
                                hb.element("td", topic_title)
                                hb.element("td", item["section"])
                                with hb.element("td"):
                                    hb.element("a", item["title"], href=item["url"])
                    for topic_title, items in topics1998.items():
                        for item in items:
                            with hb.element("tr"):
                                hb.element("td", item["circular"])
                                hb.element("td", "0000–1998")
                                hb.element("td", "")
                                hb.element("td", topic_title)
                                hb.element("td", item["section"])
                                title = item["title"]
                                if item["remarks"]:
                                    remarks = ", ".join(item["remarks"])
                                    title = f"{title or '§'} ({remarks})"
                                with hb.element("td"):
                                    hb.element("a", title, href=item["url"])
                hb.element(
                    "script",
                    resources.files()
                    .joinpath("resources", "enrich_table.js")
                    .read_text(),
                )
        minified = subprocess.run(
            ["minify", "--type", "html"],
            input=str(hb),
            text=True,
            check=True,
            capture_output=True,
        ).stdout
        with open(self.output().path, "w") as f:
            f.write(minified)
