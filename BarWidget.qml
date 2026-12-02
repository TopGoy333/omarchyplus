import QtQuick
import Quickshell
import qs.Commons as Commons
import qs.Ui

BarWidget {
  id: root
  moduleName: "topgoy333.omarchyplus"
  // On a vertical bar the host forces width to barSize (see BarModel.js), so we
  // present a square-ish slot here too; on horizontal bars keep the button's own
  // sizing untouched. `vertical` and `barSize` are injected by the base class.
  implicitWidth: root.vertical ? root.barSize : button.implicitWidth
  implicitHeight: root.vertical ? root.barSize : button.implicitHeight
  property bool popupOpen: false
  function close() { popupOpen = false }

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  function launch(action) {
    root.close()
    var source = Qt.resolvedUrl("bin/omarchyplus").toString()
    if (!source.startsWith("file://")) return
    var executable = decodeURIComponent(source.substring(7))
    // Argument array: checkout paths with spaces/quotes are never shell code.
    Quickshell.execDetached([
      "xdg-terminal-exec", "--hold", "--title=OmarchyPlus",
      "python3", "-B", executable, action
    ])
  }

  WidgetButton {
    id: button
    anchors.fill: parent
    bar: root.bar
    text: "+"
    tooltipText: strings.t("tooltip")
    onPressed: function(mouseButton) {
      if (mouseButton === Qt.RightButton) root.launch("guide")
      else root.popupOpen = !root.popupOpen
    }
  }

  PopupCard {
    id: popup
    anchorItem: root
    bar: root.bar
    owner: root
    open: root.popupOpen
    contentWidth: popup.fittedContentWidth(Commons.Style.space(300))
    contentHeight: popup.fittedContentHeight(column.implicitHeight)

    Column {
      id: column
      width: parent.width
      spacing: Commons.Style.space(8)
      Text {
        textFormat: Text.PlainText
        text: "OmarchyPlus"
        color: Commons.Color.popups.text
        font.family: Commons.Style.font.family
        font.pixelSize: Commons.Style.font.subtitle
      }
      Text {
        width: parent.width
        textFormat: Text.PlainText
        text: strings.t("description")
        wrapMode: Text.WordWrap
        color: Commons.Color.popups.text
        font.family: Commons.Style.font.family
        font.pixelSize: Commons.Style.font.body
      }
      Button {
        width: parent.width
        text: strings.t("scan")
        focusable: true
        bordered: true
        onClicked: root.launch("report")
      }
      Button {
        width: parent.width
        text: strings.t("setup")
        focusable: true
        onClicked: root.launch("setup")
      }
      Button {
        width: parent.width
        text: strings.t("guide")
        focusable: true
        onClicked: root.launch("guide")
      }
    }
  }
}
