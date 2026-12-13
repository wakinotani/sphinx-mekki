"""sphinx-mekki"""

from __future__ import annotations

import base64
import html
import mimetypes
import os
import re
import shutil
from importlib.metadata import version
from typing import Any

import cssutils
import rjsmin
from docutils import nodes
from docutils.nodes import Element, Node
from sphinx import addnodes
from sphinx.application import Sphinx
from sphinx.builders.html._assets import _CascadingStyleSheet as Stylesheet
from sphinx.builders.html._assets import _JavaScript as JavaScript
from sphinx.config import Config
from sphinx.environment import BuildEnvironment
from sphinx.environment.collectors.toctree import TocTreeCollector
from sphinx.transforms.post_transforms.images import ImageConverter
from sphinx.util import isurl, logging
from sphinx.util.images import get_image_size
from sphinx.writers.html import HTML5Translator

__version__ = version("sphinx-mekki")

logger = logging.getLogger(__name__)


EXT_NAME = "sphinx-mekki"


def guess_mimetype(filename: str) -> str:
    if not filename:
        raise ValueError(f"[{EXT_NAME}] filename cannot be empty or None.")
    mimetype = mimetypes.guess_type(filename, strict=False)[0]
    return mimetype if mimetype else "application/octet-stream"


def convert_to_base64_str(filename: str) -> str:
    if not filename:
        raise ValueError(f"[{EXT_NAME}] filename cannot be empty or None.")
    if not hasattr(convert_to_base64_str, "cache"):
        convert_to_base64_str.cache = {}
    if filename in convert_to_base64_str.cache:
        return convert_to_base64_str.cache[filename]
    ret = ""
    try:
        with open(filename, "rb") as file:
            content = file.read()
            ret = base64.b64encode(content).decode("utf-8")
            convert_to_base64_str.cache[filename] = ret
    except FileNotFoundError:
        logger.error(f"[{EXT_NAME}] File not found: {filename}")
        raise
    except Exception as e:
        logger.error(f"[{EXT_NAME}] Exception: {e}")
        raise
    return ret


def convert_to_data_uri(filename: str) -> str:
    if not filename:
        raise ValueError(f"[{EXT_NAME}] filename cannot be empty or None.")
    mimetype = guess_mimetype(filename)
    data_uri = f"data:{mimetype};base64,{convert_to_base64_str(filename)}"
    return data_uri


def embed_favicon(app: Sphinx, pagename: str, templatename: str, context: dict, doctree: Node) -> None:
    favicon_url = app.builder.globalcontext["favicon_url"]
    if favicon_url and not isurl(favicon_url):
        # convert favicon file to data_URI
        favicon_path = os.path.abspath(os.path.join(app.outdir, "_static", favicon_url))
        context["favicon_url"] = convert_to_data_uri(favicon_path)


def embed_logo(app: Sphinx, pagename: str, templatename: str, context: dict, doctree: Node) -> None:
    logo_url = app.builder.globalcontext["logo_url"]
    if logo_url and not isurl(logo_url):
        # convert logo file to data_URI
        logo_path = os.path.abspath(os.path.join(app.outdir, "_static", logo_url))
        context["logo_url"] = convert_to_data_uri(logo_path)
    # the logo of the dark scheme of the mekki theme (logo_dark option, a file
    # in html_static_path): layout.html uses logo_dark_url when it is given
    logo_dark = context.get("theme_logo_dark")
    if logo_dark and isinstance(logo_dark, str) and not isurl(logo_dark):
        logo_dark_path = os.path.abspath(os.path.join(app.outdir, "_static", logo_dark))
        context["logo_dark_url"] = convert_to_data_uri(logo_dark_path)


def setup_css_tag_helper(app: Sphinx, pagename: str, templatename: str, context: dict, doctree: Node) -> None:

    if not hasattr(setup_css_tag_helper, "cache"):
        setup_css_tag_helper.cache = {}
    pathto = context.get("pathto")

    def parse_css(css_path: str) -> str:
        css_basename = os.path.basename(css_path)
        body = ""
        if css_basename == "pygments.css":
            body = app.builder.highlighter.get_stylesheet()
        else:
            try:
                with open(css_path, encoding="utf-8") as file:
                    body = file.read()
            except FileNotFoundError:
                logger.error(f"[{EXT_NAME}] CSS file not found: {css_path}")
                raise
            except Exception as e:
                logger.error(f"[{EXT_NAME}] Exception: {e}")
                raise
        try:
            sheet = cssutils.parseString(body)
        except Exception as e:
            logger.error(f"[{EXT_NAME}] Exception: {e}")
            raise RuntimeError(f"[{EXT_NAME}] Failed to parse CSS file: {css_path}") from e

        out = ""
        for rule in sheet.cssRules:
            if rule.type == cssutils.css.CSSRule.IMPORT_RULE:
                import_css_path = os.path.abspath(os.path.join(app.outdir, "_static", rule.href))
                out += parse_css(import_css_path)
            elif rule.type == cssutils.css.CSSRule.FONT_FACE_RULE:
                for prop in rule.style:
                    if prop.name == "src":
                        src_prop_value = ""
                        # prop.value is comma-separated str. convert to python list.
                        font_src_list = prop.value.strip().split(",")
                        # logger.info(f"[{EXT_NAME}] font_src_list={font_src_list}")
                        for i, font_src in enumerate(font_src_list):
                            # font_src is whitespace-separated str. convert to python list
                            # logger.info(f"[{EXT_NAME}] font_src={font_src}")
                            font_src_item_list = font_src.split()
                            for font_src_item in font_src_item_list:
                                # logger.info(f"----\n[{EXT_NAME}] font_src_item = {font_src_item}")
                                converted = False
                                # typical font_src_item is url(font_path?sha1#anchor) or local(font_name).
                                # tokenize with regular expressions. (extracting "url(font?sha1#anchor).)
                                pattern = r"\b(\w+)\s*\(([^?]*)([^#]*)([^)]*)\)"
                                match = re.search(pattern, font_src_item)
                                # check the type is url and the url is a local path
                                if match and match.group(1) == "url" and not isurl(match.group(2)):
                                    # logger.info(f"[{EXT_NAME}] type    : {match.group(1)}")
                                    # logger.info(f"[{EXT_NAME}] font    : {match.group(2)}")
                                    # logger.info(f"[{EXT_NAME}] sha1    : {match.group(3)}")
                                    # logger.info(f"[{EXT_NAME}] anchor  : {match.group(4)}")
                                    font_path = os.path.abspath(
                                        os.path.join(os.path.dirname(css_path), match.group(2))
                                    )
                                    # logger.info(f"[{EXT_NAME}] path    : {font_path}")
                                    if os.path.exists(font_path):
                                        datauri = convert_to_data_uri(font_path)
                                        converted = True
                                        src_prop_value += " url(" + datauri + ")"
                                    else:
                                        logger.warning(f"[{EXT_NAME}] Font file not found: {font_path}")
                                if not converted:
                                    src_prop_value += " " + font_src_item
                            # append a comma to src_prop_value (to concat next font_src)
                            if i < (len(font_src_list) - 1):
                                src_prop_value += ","
                        # update font-src-list prop.value
                        prop.value = src_prop_value
                out += rule.cssText
                out += "\n"
            elif not (rule.cssText is None or rule.cssText == ""):
                out += rule.cssText
                out += "\n"
        return out

    def css_tag(css: Stylesheet) -> str:
        if not css:
            raise ValueError(f"[{EXT_NAME}] css cannot be None.")
        if css in setup_css_tag_helper.cache:
            return setup_css_tag_helper.cache[css]
        ret = ""
        attrs = []
        for key in sorted(css.attributes):
            value = css.attributes[key]
            if value is not None:
                attrs.append(f'{key}="{html.escape(value, True)}"')
        uri = pathto(css.filename, resource=True)
        attrs.append(f'href="{uri}"')

        css_path = os.path.abspath(os.path.join(app.outdir, os.path.dirname(pagename), uri))
        if os.path.exists(css_path):
            try:
                body = parse_css(css_path)
                ret = '<style type="text/css">{}</style>'.format(body.replace("\n", ""))
                setup_css_tag_helper.cache[css] = ret
            except Exception as e:
                logger.error(f"[{EXT_NAME}] Exception: {e}")
        return ret

    context["css_tag"] = css_tag


def setup_js_tag_helper(app: Sphinx, pagename: str, templatename: str, context: dict, doctree: Node) -> None:

    if not hasattr(setup_js_tag_helper, "cache"):
        setup_js_tag_helper.cache = {}
    pathto = context.get("pathto")

    def js_tag(js: JavaScript) -> str:
        if not js:
            raise ValueError(f"[{EXT_NAME}] js cannot be None.")
        if js in setup_js_tag_helper.cache:
            return setup_js_tag_helper.cache[js]
        attrs = []
        body = ""
        if isinstance(js, JavaScript):
            for key in sorted(js.attributes):
                value = js.attributes[key]
                if value is not None:
                    if key == "body":
                        body = value
                    elif key == "data_url_root":
                        attrs.append(f'data-url_root="{pathto("", resource=True)}"')
                    else:
                        attrs.append(f'{key}="{html.escape(value, True)}"')
            if js.filename:
                uri = pathto(js.filename, resource=True)
                js_path = os.path.abspath(os.path.join(app.outdir, os.path.dirname(pagename), uri))
                try:
                    with open(js_path, encoding="utf-8") as file:
                        body = file.read()
                except FileNotFoundError:
                    logger.error(f"[{EXT_NAME}] JS file not found: {js_path}")
                    raise
                except Exception as e:
                    logger.error(f"[{EXT_NAME}] Exception: {e}")
                    raise
                try:
                    body = rjsmin.jsmin(body)
                except Exception as e:
                    logger.error(f"[{EXT_NAME}] Exception: {e}")
                    raise RuntimeError(f"[{EXT_NAME}] Failed to parse JS file: {js_path}") from e

        else:
            # str value (old styled)
            attrs.append(f'src="{pathto(js, resource=True)}"')

        ret = ""
        if attrs:
            ret = f"<script {' '.join(attrs)}>{body}</script>"
        else:
            ret = f"<script>{body}</script>"
        setup_js_tag_helper.cache[js] = ret
        return ret

    context["js_tag"] = js_tag


def _parse_pixel_value(value: str) -> int | None:
    m = re.match(r"^(\d+(?:\.\d+)?)\s*(?:px)?$", value.strip())
    return round(float(m.group(1))) if m else None


class MekkiImageConverter(ImageConverter):
    default_priority = 200

    def _builder_cls(self) -> type:
        # SphinxTransform.app is deprecated since Sphinx 9.0 (removed in 11);
        # env._builder_cls is what Sphinx's own image converters use instead.
        # Fall back to the builder instance on Sphinx < 9, which lacks it.
        builder_cls = getattr(self.env, "_builder_cls", None)
        return builder_cls if builder_cls is not None else type(self.app.builder)

    def match(self, node: Node) -> bool:
        builder_cls = self._builder_cls()
        if not builder_cls.supported_image_types:
            return False
        return builder_cls.supported_data_uri_images

    def handle(self, node: Node) -> None:
        try:
            node["alt"] = node["uri"]
            path = os.path.join(self.env.srcdir, node["uri"])
            node["uri"] = convert_to_data_uri(path)
            # when :scale: is set, fill in any missing dimension so Sphinx can apply
            # the scale without needing to read the (now base64) image URI
            if "scale" in node and not ("width" in node and "height" in node):
                size = get_image_size(path)
                if size:
                    orig_w, orig_h = size
                    if "width" not in node and "height" not in node:
                        node["width"] = str(orig_w)
                        node["height"] = str(orig_h)
                    elif "height" not in node:
                        spec_w = _parse_pixel_value(node["width"])
                        if spec_w and orig_w:
                            node["height"] = str(round(spec_w * orig_h / orig_w))
                    else:
                        spec_h = _parse_pixel_value(node["height"])
                        if spec_h and orig_h:
                            node["width"] = str(round(spec_h * orig_w / orig_h))
        except Exception as e:
            logger.error(f"[{EXT_NAME}] Exception: {e}")


def add_static_path(app: Sphinx) -> None:
    app.config.html_static_path.append(os.path.join(os.path.abspath(os.path.dirname(__file__)), "_static"))


download_index = {}


class download_reference(Element):
    pass


def visit_download_reference_html(writer: MekkiHTML5Translator, node: Element) -> None:

    global download_index

    if writer.builder.current_docname not in download_index:
        # key is not in the dict
        download_index[writer.builder.current_docname] = 0
    download_index[writer.builder.current_docname] += 1

    path = os.path.join(writer.builder.srcdir, os.path.dirname(writer.builder.current_docname))
    path = os.path.join(path, node["reftarget"])
    path = os.path.normpath(path)
    basename = os.path.basename(path)
    mimetype = guess_mimetype(path)
    base64_str = convert_to_base64_str(path)

    index = download_index[writer.builder.current_docname]

    script_atts = {"type": "text/javascript"}
    writer.body.append(writer.starttag(node, "script", "", **script_atts))
    writer.body.append(f"var content_{index} = '{base64_str}';")
    writer.body.append("</script>\n")

    atts = {
        "class": "reference download embed",
        "href": "#",
        "ids": [],
        "onclick": "",
        "download": "",
    }
    atts["ids"] = [f"content_{index}"]
    atts["href"] = "#" + basename
    atts["download"] = basename
    atts["onclick"] = f"mekki_handle_download(content_{index}, '{mimetype}', 'content_{index}')"
    writer.body.append(writer.starttag(node, "a", "", **atts))


def depart_download_reference_html(writer: MekkiHTML5Translator, node: Element) -> None:
    writer.body.append("</a>")


class MekkiHTML5Translator(HTML5Translator):
    # override sphinx.writers.html.HTML5Translator.get_secnumber
    def get_secnumber(self, node: Element) -> tuple[int, ...] | None:
        # modify not to use node['secnumber']
        # if node.get('secnumber'):
        #    return node['secnumber']

        if isinstance(node.parent, nodes.section):
            if self.builder.name == "singlehtml":
                docname = self.docnames[-1]
                anchorname = "{}/#{}".format(docname, node.parent["ids"][0])
                if anchorname not in self.builder.secnumbers:
                    anchorname = f"{docname}/"  # try first heading which has no anchor
            else:
                anchorname = "#" + node.parent["ids"][0]
                if anchorname not in self.builder.secnumbers:
                    anchorname = ""  # try first heading which has no anchor

            if self.builder.secnumbers.get(anchorname):
                return self.builder.secnumbers[anchorname]
        elif isinstance(node, nodes.reference):
            if node.get("secnumber") and node.get("internal") and node.get("refuri"):
                anchorname = ""
                if node.get("anchorname"):
                    anchorname = node["anchorname"]
                return self.builder.secnumbers.get(anchorname)

        return None

    # override sphinx.writers.html.HTML5Translator.visit_reference
    def visit_reference(self, node: Element) -> None:
        atts = {"class": "reference"}
        if node.get("internal") or "refuri" not in node:
            atts["class"] += " internal"
        else:
            atts["class"] += " external"
        if "refuri" in node:
            atts["href"] = node["refuri"] or "#"
            if self.settings.cloak_email_addresses and atts["href"].startswith("mailto:"):
                atts["href"] = self.cloak_mailto(atts["href"])
                self.in_mailto = True
        else:
            assert "refid" in node, 'References must have "refuri" or "refid" attribute.'
            atts["href"] = "#" + node["refid"]
        if not isinstance(node.parent, nodes.TextElement):
            assert len(node) == 1 and isinstance(node[0], nodes.image)  # NoQA: PT018
            atts["class"] += " image-reference"
        if "reftitle" in node:
            atts["title"] = node["reftitle"]
        if "target" in node:
            atts["target"] = node["target"]
        self.body.append(self.starttag(node, "a", "", **atts))

        if isinstance(node.parent, nodes.TextElement):
            # modified to use get_secnumber(node) instead of node['secnumber']
            secnumber = self.get_secnumber(node)
            if secnumber:
                self.body.append(("%s" + self.secnumber_suffix) % ".".join(map(str, secnumber)))


class MekkiTocTreeCollector(TocTreeCollector):
    def assign_section_numbers(self, env: BuildEnvironment) -> list[str]:

        def _walk_toc(node: Element) -> None:
            for subnode in node.children:
                if isinstance(subnode, nodes.bullet_list):
                    _walk_toc(subnode)
                elif isinstance(subnode, nodes.list_item):
                    _walk_toc(subnode)
                elif isinstance(subnode, addnodes.only):
                    _walk_toc(subnode)
                elif isinstance(subnode, addnodes.toctree):
                    _walk_toctree(subnode)

        def _walk_toctree(toctreenode: addnodes.toctree) -> None:
            for _title, ref in toctreenode["entries"]:
                if ref in env.tocs:
                    _walk_toc(env.tocs[ref])
                    rewrite_needed.append(ref)

        if env.toc_secnumbers:
            for docname in env.toc_secnumbers:
                keys = list(env.toc_secnumbers[docname])
                if keys:
                    remove_len = len(env.toc_secnumbers[docname][keys[0]])
                    for key in keys:
                        env.toc_secnumbers[docname][key] = env.toc_secnumbers[docname][key][remove_len:]
        rewrite_needed = []
        return rewrite_needed

    def assign_figure_numbers(self, env: BuildEnvironment) -> list[str]:

        if env.toc_fignumbers:
            for docname in env.toc_fignumbers:
                for figtype in env.toc_fignumbers[docname]:
                    for i, fig_id in enumerate(env.toc_fignumbers[docname][figtype]):
                        env.toc_fignumbers[docname][figtype][fig_id] = (i + 1,)
        rewrite_needed = []
        return rewrite_needed


def clear_caches() -> None:
    """Clear the module-level caches and counters kept during a build."""
    for func in (convert_to_base64_str, setup_css_tag_helper, setup_js_tag_helper):
        if hasattr(func, "cache"):
            func.cache.clear()
    download_index.clear()


def reset_caches(app: Sphinx, *args: Any) -> None:
    # caches are keyed by file path only, so they must not outlive a build;
    # otherwise a rebuild in the same process embeds stale file contents
    clear_caches()


def build_finished(app: Sphinx, exception: Exception) -> None:

    # remove outdir/_static
    d = os.path.join(app.outdir, "_static")
    if os.path.exists(d):
        shutil.rmtree(d)

    # remove outdir/_downloads
    d = os.path.join(app.outdir, "_downloads")
    if os.path.exists(d):
        shutil.rmtree(d)


# a self-contained page has no other pages to link to (global toc, previous/next
# links, search, source link), so the sidebar only holds the page's own toc
# (_templates/mekki_localtoc.html)
MEKKI_SIDEBARS = {"**": ["mekki_localtoc.html"]}

# mekki theme options for a self-contained page: the logo links to the page top
# without the project title, and no related bars (links to other pages)
MEKKI_THEME_OPTIONS = {"logo_link": "top", "show_sidebar_title": "false", "relbar": "false"}

MEKKI_TEMPLATES_PATH = os.path.join(os.path.abspath(os.path.dirname(__file__)), "_templates")


def set_default_sidebars(app: Sphinx, config: Config) -> None:
    # make mekki_localtoc.html available
    if MEKKI_TEMPLATES_PATH not in config.templates_path:
        config.templates_path = [*config.templates_path, MEKKI_TEMPLATES_PATH]
    # html_sidebars of the project wins over the theme's sidebars;
    # only fill it in when the project does not set it
    if not config.html_sidebars:
        config.html_sidebars = MEKKI_SIDEBARS
    # with the mekki theme, let the logo link to the top of the page instead of
    # the root document, show only the logo without the project title, and
    # hide the related bars, unless the project sets these options (other themes do not know them,
    # and Sphinx warns about unknown theme options)
    if config.html_theme == "mekki":
        config.html_theme_options = {**MEKKI_THEME_OPTIONS, **config.html_theme_options}


def show_local_toc(app: Sphinx, pagename: str, templatename: str, context: dict[str, Any], doctree: Node) -> None:
    # Sphinx only sets display_toc for a page with more than one section;
    # show the local toc on every page that has one
    if context.get("toc"):
        context["display_toc"] = True


def setup_cssutils() -> None:

    import logging

    # suppress cssutils logging messages
    cssutils.log.setLevel(logging.CRITICAL)

    # Use minified CSS
    cssutils.ser.prefs.useMinified()


def setup(app: Sphinx) -> dict[str, Any]:

    # the mekki theme now lives in the separate "mekki" package;
    # load it for backward compatibility (registers the theme)
    app.setup_extension("mekki")

    # sidebar: the local toc only, shown on every page; with the mekki theme,
    # the logo links to the page top, the project title and the related bars are hidden
    app.connect("config-inited", set_default_sidebars)
    app.connect("html-page-context", show_local_toc)

    # embed image/figure directives
    app.add_post_transform(MekkiImageConverter)
    # embed favicon, logo
    app.connect("html-page-context", embed_favicon)
    app.connect("html-page-context", embed_logo)

    # setup cssutils
    setup_cssutils()

    # embed css
    app.connect("html-page-context", setup_css_tag_helper)

    # embed js
    app.connect("html-page-context", setup_js_tag_helper)

    # embed download directives
    app.connect("builder-inited", add_static_path)
    app.add_js_file("mekki_handle_download.js")
    app.add_node(
        download_reference,
        html=(visit_download_reference_html, depart_download_reference_html),
        override=True,
    )

    # support mekki style section numbers
    app.add_env_collector(MekkiTocTreeCollector)
    app.set_translator("html", MekkiHTML5Translator)

    # remove unused files
    app.connect("build-finished", build_finished, priority=950)

    # do not let caches survive across builds in the same process
    app.connect("builder-inited", reset_caches)
    app.connect("build-finished", reset_caches)

    return {
        "version": __version__,
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
