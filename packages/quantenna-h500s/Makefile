include $(TOPDIR)/rules.mk

PKG_NAME:=quantenna-h500s
PKG_VERSION:=1.0
PKG_RELEASE:=3
PKG_LICENSE:=GPL-2.0-only

include $(INCLUDE_DIR)/package.mk

define Package/quantenna-h500s
  SECTION:=net
  CATEGORY:=Network
  TITLE:=Quantenna QT3740 5 GHz Wi-Fi support for the Sercomm H500-s
  DEPENDS:=+call_qcsapi
  PKGARCH:=all
endef

define Package/quantenna-h500s/description
  Configures the Quantenna 5 GHz module of the Sercomm H500-s from
  /etc/config/quantenna over QCSAPI, re-applies the configuration when
  the module reboots and exposes its status on ubus (object "quantenna").
  The module firmware (u-boot.bin, topaz-linux.lzma.img) must be in /etc/wlan.
endef

define Package/quantenna-h500s/conffiles
/etc/config/quantenna
endef

define Build/Compile
endef

define Package/quantenna-h500s/install
	$(INSTALL_DIR) $(1)/etc/config $(1)/etc/init.d $(1)/etc/uci-defaults $(1)/usr/libexec/quantenna $(1)/usr/libexec/rpcd $(1)/usr/libexec/platform
	$(INSTALL_CONF) ./files/quantenna.config $(1)/etc/config/quantenna
	$(INSTALL_BIN) ./files/quantenna.init $(1)/etc/init.d/quantenna
	$(INSTALL_DATA) ./files/quantenna.uci-defaults $(1)/etc/uci-defaults/90-quantenna-tftp
	$(INSTALL_BIN) ./files/qtn-apply $(1)/usr/libexec/quantenna/qtn-apply
	$(INSTALL_BIN) ./files/quantenna.rpcd $(1)/usr/libexec/rpcd/quantenna
	$(INSTALL_BIN) ./files/packet-steering.sh $(1)/usr/libexec/platform/packet-steering.sh
	$(INSTALL_DATA) ./files/steering.uci-defaults $(1)/etc/uci-defaults/92-h500s-steering
endef

$(eval $(call BuildPackage,quantenna-h500s))
