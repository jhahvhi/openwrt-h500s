# Clientes RPC/raw de Quantenna QCSAPI (código de danitool/openwrt-pkgs, GPL-2.0)
include $(TOPDIR)/rules.mk

PKG_NAME:=call_qcsapi
PKG_VERSION:=1.0.2
PKG_RELEASE:=1
PKG_LICENSE:=GPL-2.0
PKG_BUILD_DEPENDS:=libtirpc

include $(INCLUDE_DIR)/package.mk

define Package/call_qcsapi
  SECTION:=net
  CATEGORY:=Network
  TITLE:=Quantenna QCSAPI command-line clients (sockrpc + raw ethernet)
  DEPENDS:=+libtirpc
endef

TARGET_CFLAGS += -include string.h -I$(STAGING_DIR)/usr/include/tirpc -I. -D_GNU_SOURCE \
	-fPIC -O2 -Wall -Wno-unused-variable -Wno-unused-parameter -Wno-implicit-function-declaration \
	-Wno-incompatible-pointer-types -Wno-int-conversion
TARGET_LDFLAGS += -ltirpc

define Build/Prepare
	$(call Build/Prepare/Default)
	$(CP) ./src/* $(PKG_BUILD_DIR)/
endef

define Build/Compile
	$(MAKE) -C $(PKG_BUILD_DIR) CC="$(TARGET_CC)" CFLAGS="$(TARGET_CFLAGS)" LDFLAGS="$(TARGET_LDFLAGS)"
endef

define Package/call_qcsapi/install
	$(INSTALL_DIR) $(1)/usr/bin
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/call_qcsapi_sockrpc $(1)/usr/bin/
	$(INSTALL_BIN) $(PKG_BUILD_DIR)/call_qcsapi_raw $(1)/usr/bin/
endef

$(eval $(call BuildPackage,call_qcsapi))
