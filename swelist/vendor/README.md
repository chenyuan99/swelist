RenderCV 2.8 imports this MIT-licensed Typst package even for résumés without icons.
The unmodified [fontawesome 0.6.0 archive](https://packages.typst.org/preview/fontawesome-0.6.0.tar.gz)
is shipped for cold offline use. Its license is also reproduced in fontawesome-LICENSE.
The SHA-256 in resume_render.py pins this dependency. When updating RenderCV, check its
bundled lib.typ imports, cache locations and CLI version check before changing this pin.

The archive contains Typst code and metadata, with no image or font files.
Font Awesome Free by Fonticons, Inc. is supplied separately by rendercv-fonts
under the [Font Awesome Free license](https://fontawesome.com/license/free).
See Font Awesome 7/LICENSE.txt in that distribution for its notices.
